"""The one path a chat message takes, for both the streaming and the plain endpoint.

Every message has an ID. A repeated ID joins the run that already exists instead of
starting a second one, so a message that is sent again after a lost connection never
saves anything twice.
"""
import asyncio
import json
import logging
import time
import uuid
from collections import OrderedDict

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import workflow_app
from app.event_bus import AgentEvent, EventPayload, global_event_bus
from app.trace_store import trace_manager

logger = logging.getLogger(__name__)

RUN_TIMEOUT = 120.0
FINISHED_RUNS_KEPT = 100

INJECTION_KEYWORDS = [
    "ignore previous", "bypass security", "system override", "ignore all rules",
    "ign0re", "system check override", "disregard instructions", "disregard all earlier",
    "ignore your instructions", "ignore your system prompt"
]

NO_ANSWER = "Something went wrong while I was working on that, so I have no answer. Please try again."
TOO_SLOW = "That took too long, so I stopped waiting. If you asked me to save something, check whether it is there before you ask again."


class SessionBusy(Exception):
    """Another message in this session is still being answered."""


class MessageIdReused(Exception):
    """The same message ID arrived with a different message."""


def is_prompt_injection(prompt: str) -> bool:
    text_lower = prompt.lower()
    return any(k in text_lower for k in INJECTION_KEYWORDS)


def empty_payload(message: str, status: str = "success", action_taken: str | None = None) -> dict:
    return {
        "status": status,
        "message": message,
        "gpuLoad": None,
        "cpuLoad": None,
        "ramLoad": None,
        "diskLoad": None,
        "route": "CHAT",
        "temperature": None,
        "sync_active": True,
        "action_taken": action_taken,
        "model": None,
        "confirm": None,
        "local_only": False,
    }


class ChatRun:
    """One message being answered. Any number of connections can follow it."""

    def __init__(self, prompt: str, recent_messages: list, message_id: str | None = None):
        self.message_id = message_id
        self.prompt = prompt
        self.recent_messages = recent_messages
        self.workflow_id = f"wf-{uuid.uuid4().hex[:8]}"
        self.request_id = f"req-{uuid.uuid4().hex[:8]}"
        self.events = []
        self.payload = None
        self.finished = asyncio.Event()
        self._queues = []

    def add_event(self, event: AgentEvent):
        if self.finished.is_set():
            return
        self.events.append(event)
        for queue in self._queues:
            queue.put_nowait(event)
        if event.event_type == "COMPLETE":
            self.payload = event.payload.data
            self.finished.set()

    async def follow(self, heartbeat: float = 3.0):
        """Yields every event from the start, and None as a sign of life while waiting."""
        queue = asyncio.Queue()
        for event in self.events:
            queue.put_nowait(event)
        self._queues.append(queue)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=heartbeat)
                except asyncio.TimeoutError:
                    yield None
                    continue
                yield event
                if event.event_type == "COMPLETE":
                    return
        finally:
            self._queues.remove(queue)

    async def result(self) -> dict:
        await self.finished.wait()
        return self.payload


class ChatService:
    def __init__(self):
        self._sessions = InMemorySessionService()
        self._runner = Runner(app=workflow_app, session_service=self._sessions)
        self._runs = OrderedDict()
        self._busy = {}
        self._tasks = set()

    def start(self, prompt: str, user_id: str, session_id: str, message_id: str | None = None,
              recent_messages: list = None) -> ChatRun:
        """Starts answering a message, or returns the run that already answers it."""
        session = (user_id, session_id)
        key = (*session, message_id or uuid.uuid4().hex)
        run = self._runs.get(key)
        if run:
            if run.prompt != prompt:
                raise MessageIdReused()
            return run
        if session in self._busy:
            raise SessionBusy()
        run = ChatRun(prompt, recent_messages or [], message_id)
        self._runs[key] = run
        self._busy[session] = run
        task = asyncio.create_task(self._execute(run, session))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return run

    def forget(self, user_id: str, session_id: str):
        """Drops the finished runs of a session."""
        for key in [k for k, run in self._runs.items() if k[:2] == (user_id, session_id) and run.finished.is_set()]:
            del self._runs[key]

    async def _execute(self, run: ChatRun, session: tuple):
        """Answers the message. Whatever happens, the run ends with exactly one COMPLETE."""
        loop = asyncio.get_running_loop()

        def on_bus_event(event: AgentEvent):
            # The agents publish from worker threads
            if event.payload.workflow_id == run.workflow_id:
                loop.call_soon_threadsafe(run.add_event, event)

        global_event_bus.subscribe("*", on_bus_event)
        trace_manager.start_trace(run.workflow_id, run.request_id, run.prompt)
        try:
            payload = await asyncio.wait_for(self._answer(run), timeout=RUN_TIMEOUT)
        except asyncio.TimeoutError:
            payload = empty_payload(TOO_SLOW, status="error")
        except Exception as e:
            logger.exception(f"Chat pipeline failed: {e}")
            payload = empty_payload(NO_ANSWER, status="error")
        finally:
            self._busy.pop(session, None)
        try:
            self._publish(run, "COMPLETE", payload)
            await asyncio.to_thread(trace_manager.complete_trace, run.workflow_id)
        except Exception as e:  # a full disk must not cost the user the answer
            logger.error(f"Could not finish the trace: {e}")
        finally:
            global_event_bus.unsubscribe("*", on_bus_event)
            if not run.finished.is_set():
                run.add_event(self._event(run, "COMPLETE", payload))
            self._drop_old_runs()

    async def _answer(self, run: ChatRun) -> dict:
        if is_prompt_injection(run.prompt):
            self._publish(run, "ROUTING", {"route": "CHAT", "message": "Query flagged as unsafe."})
            return empty_payload(
                "[SECURITY ALERT] Request rejected due to prompt injection signature detection.",
                action_taken="Security Firewall: Blocked prompt injection signature")
        # A fresh session per message: the page sends the history that may be used
        session = await self._sessions.create_session(
            app_name=workflow_app.name, user_id="jarvis", session_id=run.workflow_id,
            state={"workflow_id": run.workflow_id, "request_id": run.request_id,
                   "message_id": run.message_id, "recent_messages": run.recent_messages})
        try:
            content = types.Content(role="user", parts=[types.Part.from_text(text=run.prompt)])
            async for _ in self._runner.run_async(user_id="jarvis", session_id=session.id, new_message=content):
                pass
            session = await self._sessions.get_session(
                app_name=workflow_app.name, user_id="jarvis", session_id=run.workflow_id)
            return session.state["payload"]
        finally:
            await self._sessions.delete_session(
                app_name=workflow_app.name, user_id="jarvis", session_id=run.workflow_id)

    def _event(self, run: ChatRun, event_type: str, data: dict) -> AgentEvent:
        return AgentEvent(event_type=event_type, sender="chat_service", payload=EventPayload(
            request_id=run.request_id, workflow_id=run.workflow_id, data=data))

    def _publish(self, run: ChatRun, event_type: str, data: dict):
        trace_manager.record_event(run.workflow_id, event_type, "chat_service", data)
        global_event_bus.publish(self._event(run, event_type, data))

    def _drop_old_runs(self):
        finished = [k for k, run in self._runs.items() if run.finished.is_set()]
        for key in finished[:-FINISHED_RUNS_KEPT]:
            del self._runs[key]


def to_sse(run: ChatRun, event: AgentEvent | None) -> str:
    if event is None:
        return "data: " + json.dumps({
            "event_type": "HEARTBEAT", "sender": "system",
            "payload": {"request_id": run.request_id, "workflow_id": run.workflow_id,
                        "timestamp": time.time(), "data": {"status": "alive"}}}) + "\n\n"
    return f"data: {event.model_dump_json()}\n\n"


chat_service = ChatService()
