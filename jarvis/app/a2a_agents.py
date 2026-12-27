import re
from datetime import datetime
from typing import Dict, Any

from app.event_bus import global_event_bus, AgentEvent, EventPayload
from app.trace_store import trace_manager
from tools.mcp_client import call_mcp_tool
from app.memory_agent import clean_fact_offline
from app import ai_provider, assistant, confirmations, launcher, notes
from app.briefing import build_briefing
from app.memory_store import add_fact, derive_mission_title, find_facts, recall_facts
from app.mission_planner import create_mission
from app.reminder_parser import deterministic_parse, has_impossible_time
from app.reminder_time import describe
from app.reminder_store import InvalidReminder, add_reminder, list_reminders
from app.router import classify, is_change_request, is_small_talk, strip_politeness

STREAM_SECONDS = 1.2  # the longest time spent on showing a finished text word by word

def missing_detail(intent: str, prompt: str) -> str | None:
    """Returns what to ask when a request to save something doesn't say what."""
    core = strip_politeness(prompt).strip(" .!?")
    if intent == "MEMORY_STORE" and clean_fact_offline(core).lower() in ("", "remember", "that", "this", "my"):
        return "What should I remember?"
    if intent == "MISSION" and derive_mission_title(core).lower() in ("mission: ", "mission: mission"):
        return "What is the goal of the mission? For example: \"Create a mission to learn Rust\"."
    if intent == "REMINDER":
        if has_impossible_time(core):
            return "I can't read the time in that. When should I remind you? For example: \"at 5:30 PM\"."
        title = deterministic_parse(core)["title"].lower()
        if title in ("", "take action", "remind", "remind me", "me", "reminder", "a reminder", "new reminder", "set a reminder", "create a reminder", "add a reminder"):
            return "What should I remind you about, and when? For example: \"Remind me to call home at 6 PM\"."
    return None

class A2AAgentBase:
    def __init__(self, name: str):
        self.name = name

    def publish_event(self, event_type: str, workflow_id: str, request_id: str, data: Dict[str, Any]):
        payload = EventPayload(
            request_id=request_id,
            workflow_id=workflow_id,
            data=data
        )
        event = AgentEvent(
            event_type=event_type,
            sender=self.name,
            payload=payload
        )
        # Record trace
        trace_manager.record_event(workflow_id, event_type, self.name, data)
        # Publish to event bus
        global_event_bus.publish(event)

class OrchestratorAgent(A2AAgentBase):
    def __init__(self):
        super().__init__("orchestrator")

    def run(self, workflow_id: str, request_id: str, prompt: str) -> str:
        self.publish_event("THINKING", workflow_id, request_id, {"message": "Analyzing prompt..."})
        intent = classify(prompt)
        self.publish_event("ROUTING", workflow_id, request_id, {"route": intent, "message": f"Routing intent resolved: [{intent}]"})
        self.publish_event("INTENT_DETECTED", workflow_id, request_id, {"intent": intent, "prompt": prompt})
        return intent

class BackgroundDataAgent(A2AAgentBase):
    def __init__(self):
        super().__init__("Background_Data_Agent")

    def handle_intent(self, workflow_id: str, request_id: str, intent: str, prompt: str, message_id: str = None) -> dict:
        """Does the work for the intent. Returns {"intent", "prompt", "raw_data"}.

        The message ID is saved with a reminder, so the same message never adds it twice.
        """

        self.publish_event("THINKING", workflow_id, request_id, {"message": f"BackgroundDataAgent handling background tasks for intent [{intent}]..."})

        question = missing_detail(intent, prompt)
        if question:
            return {"intent": "QUESTION", "prompt": prompt, "raw_data": {"question": question}}

        import concurrent.futures

        raw_data = {}
        final_intent = intent
        
        # Helper functions for execution of tool calls
        def run_system_stats():
            self.publish_event("TOOL_START", workflow_id, request_id, {"tool": "get_system_stats", "message": "Invoking MCP get_system_stats..."})
            try:
                stats = call_mcp_tool("get_system_stats")
                self.publish_event("TOOL_COMPLETE", workflow_id, request_id, {"tool": "get_system_stats", "stats": stats})
                return stats
            except Exception as e:
                self.publish_event("TOOL_ERROR", workflow_id, request_id, {"tool": "get_system_stats", "error": str(e)})
                raise e

        def run_memory_store():
            self.publish_event("MEMORY_STORE", workflow_id, request_id, {"message": "Extracting and storing fact..."})
            fact_text = clean_fact_offline(strip_politeness(prompt))

            try:
                stored = add_fact(fact_text)
                memory_status = stored.get("status", "created")
                self.publish_event("MEMORY_STORED", workflow_id, request_id, {
                    "fact": fact_text,
                    "status": memory_status
                })
                return {"stored_fact": fact_text, "memory_status": memory_status}
            except Exception as e:
                self.publish_event("MEMORY_ERROR", workflow_id, request_id, {"error": str(e)})
                raise e

        def run_memory_recall():
            self.publish_event("MEMORY_RECALL", workflow_id, request_id, {"message": "Searching semantic memory..."})
            try:
                result = recall_facts(prompt)
                if not result.get("fact"):
                    result["related"] = [f["fact"] for f in find_facts(prompt, limit=3)]
                self.publish_event("MEMORY_RECALLED", workflow_id, request_id, {"result": result})
                return result
            except Exception as e:
                self.publish_event("MEMORY_ERROR", workflow_id, request_id, {"error": str(e)})
                raise e

        def run_reminder():
            self.publish_event("REMINDER_CREATE", workflow_id, request_id, {"message": "Scheduling temporal reminder..."})
            try:
                parsed = deterministic_parse(prompt)
                rem = add_reminder(
                    title=parsed["title"],
                    rtype=parsed["type"],
                    time=parsed["time"],
                    day=parsed["day"],
                    source_id=message_id
                )
                self.publish_event("REMINDER_CREATED", workflow_id, request_id, {"reminder": rem})
                return rem
            except Exception as e:
                self.publish_event("REMINDER_ERROR", workflow_id, request_id, {"error": str(e)})
                raise e

        def ask_to_open():
            name = launcher.requested_name(strip_politeness(prompt))
            target = launcher.approved().get(name)
            return confirmations.ask_to_open(name, target) if target else None

        def run_mission():
            self.publish_event("MISSION_CREATE", workflow_id, request_id, {"message": "Deconstructing goal into mission tasks..."})
            try:
                mission = create_mission(prompt)
                self.publish_event("MISSION_CREATED", workflow_id, request_id, {"mission": mission})
                return mission
            except Exception as e:
                self.publish_event("MISSION_ERROR", workflow_id, request_id, {"error": str(e)})
                raise e

        try:
            futures = {}
            # Parallel logic: a recall that also mentions system metrics runs both
            is_sys_query = bool(re.search(r"\b(?:system|telemetry|cpu|ram|gpu|diagnostics)\b", prompt, re.IGNORECASE))
            run_sys = (intent == "SYSTEM") or (intent == "MEMORY_RECALL" and is_sys_query)
            run_mem = (intent == "MEMORY_RECALL")

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                if run_sys:
                    futures["stats"] = executor.submit(run_system_stats)
                if run_mem:
                    futures["recalled"] = executor.submit(run_memory_recall)
 
                # Handle other cases
                if intent == "MEMORY_STORE":
                    futures["store"] = executor.submit(run_memory_store)
                elif intent == "REMINDER":
                    futures["reminder"] = executor.submit(run_reminder)
                elif intent == "MISSION":
                    futures["mission"] = executor.submit(run_mission)
                elif intent == "AGENDA":
                    futures["reminders"] = executor.submit(list_reminders)
                elif intent == "BRIEFING":
                    futures["briefing"] = executor.submit(build_briefing)
                elif intent == "OPEN":
                    futures["card"] = executor.submit(ask_to_open)
                elif intent == "NOTES":
                    futures["notes"] = executor.submit(notes.search, prompt)
 
                for name, future in futures.items():
                    res = future.result()
                    if name == "stats":
                        raw_data["stats"] = res
                    elif name == "recalled":
                        raw_data["recalled_fact"] = res
                    elif name == "store":
                        raw_data["stored_fact"] = res["stored_fact"]
                        raw_data["memory_status"] = res["memory_status"]
                    elif name == "reminder":
                        raw_data["created_reminder"] = res
                    elif name == "mission":
                        raw_data["created_mission"] = res
                    elif name in ("reminders", "briefing", "notes", "card"):
                        raw_data[name] = res

        except InvalidReminder as e:
            return {"intent": "QUESTION", "prompt": prompt, "raw_data": {"question": str(e)}}
        except Exception as e:
            self.publish_event("TOOL_FAILURE", workflow_id, request_id, {"error": str(e), "failed_intent": intent})
            raw_data["failed_intent"] = intent
            raw_data["error"] = str(e)
            final_intent = "TOOL_FAILURE"

        result = {"intent": final_intent, "prompt": prompt, "raw_data": raw_data}
        self.publish_event("BACKGROUND_DATA_COMPLETE", workflow_id, request_id, result)
        return result

class AssistantAgent(A2AAgentBase):
    """Lets the AI model answer, with the tools it is allowed to use."""

    def __init__(self):
        super().__init__("Assistant_Agent")

    def run(self, workflow_id: str, request_id: str, prompt: str, history: list, message_id: str | None) -> dict | None:
        self.publish_event("THINKING", workflow_id, request_id, {"message": "Asking the AI model..."})
        return assistant.answer(
            prompt, history, message_id or workflow_id,
            lambda event_type, data: self.publish_event(event_type, workflow_id, request_id, data))

class UIFrontendAgent(A2AAgentBase):
    def __init__(self):
        super().__init__("UI_Frontend_Agent")
    def _stream(self, text: str, workflow_id: str, request_id: str):
        import time
        words = text.split(" ")
        pause = min(0.04, STREAM_SECONDS / len(words))
        for i, word in enumerate(words):
            chunk = f" {word}" if i > 0 else word
            self.publish_event("PARTIAL_TEXT", workflow_id, request_id, {"text": chunk})
            time.sleep(pause)

    def _handle_tool_failure(self, raw_data: dict, workflow_id: str, request_id: str):
        failed_intent = raw_data.get("failed_intent", "SYSTEM")
        error_msg = raw_data.get("error", "Unknown connection error")
        action_taken = f"System Error Handler: Intercepted tool exception for {failed_intent} ({error_msg})"
        message = {
            "SYSTEM": "I couldn't read this computer's stats just now.",
            "MEMORY_RECALL": "I couldn't read your memories just now.",
            "AGENDA": "I couldn't read your agenda just now.",
            "BRIEFING": "I couldn't put your briefing together just now.",
            "NOTES": "I couldn't read your notes just now.",
        }.get(failed_intent, "Something went wrong, so I didn't save that. Please try again.")
        self._stream(message, workflow_id, request_id)
        return message, action_taken

    def _handle_system(self, raw_data: dict, workflow_id: str, request_id: str):
        """Reports the readings as they are. No AI: it could only repeat or change them."""
        stats = raw_data.get("stats", {})
        labels = [("CPU load", "cpuLoad", "%"), ("RAM in use", "ramLoad", "%"), ("Disk in use", "diskLoad", "%"),
                  ("GPU load", "gpuLoad", "%"), ("CPU temperature", "temperature", "\u00b0C")]
        lines = [f"- {label}: {'not available' if stats.get(key) is None else str(stats[key]) + unit}" for label, key, unit in labels]
        high = [label for label, key, _ in labels[:3] if (stats.get(key) or 0) >= 90]
        ending = f"{' and '.join(high)} {'is' if len(high) == 1 else 'are'} high." if high else "Nothing is close to its limit."
        message = "Here is your System Diagnostics Report:\n" + "\n".join(lines) + f"\n{ending}"
        self._stream(message, workflow_id, request_id)
        return message, "Executed MCP Tool: get_system_stats"

    def _handle_memory_store(self, raw_data: dict, workflow_id: str, request_id: str):
        stored_fact = raw_data.get("stored_fact", "")
        if raw_data.get("memory_status", "created") == "acknowledged":
            message = "I already have that noted."
            action_taken = "Memory Engine: Verified duplicate fact (Ignored duplication)"
        else:
            message = f"I've noted that down for you: \"{stored_fact}\"."
            action_taken = f"Memory Engine: Stored fact '{stored_fact}' in local database"
        self._stream(message, workflow_id, request_id)
        return message, action_taken

    def _handle_memory_recall(self, raw_data: dict, workflow_id: str, request_id: str):
        result = raw_data.get("recalled_fact") or {}
        fact, related = result.get("fact"), result.get("related")
        confidence = result.get("confidence", 0.0)
        if fact:
            message = f"Based on my memory, {fact}." if confidence >= 0.80 else f"I am not entirely sure, but I recall: {fact}."
            action_taken = f"Memory Engine: Recalled fact matching query (Confidence: {int(confidence*100)}%)"
        elif related:
            message = "I'm not sure, but this is what I have saved that may fit:\n" + "\n".join(f"- {f}" for f in related)
            action_taken = f"Memory Engine: Found {len(related)} related facts"
        else:
            message = "I don't have a reliable memory for that."
            action_taken = "Memory Engine: Queried fact, found no reliable match"
        self._stream(message, workflow_id, request_id)
        return message, action_taken

    def _handle_reminder(self, raw_data: dict, workflow_id: str, request_id: str):
        reminder = raw_data.get("created_reminder", {})
        message = f"I've added \"{reminder.get('title')}\" to your agenda for {describe(reminder, datetime.now())}."
        self._stream(message, workflow_id, request_id)
        return message, f"Reminder Engine: Queued task '{reminder.get('title')}' in Agenda"

    def _handle_agenda(self, raw_data: dict, workflow_id: str, request_id: str):
        pending = sorted((r for r in raw_data.get("reminders", []) if r["state"] != "done"), key=lambda r: r["due_at"] or "9")
        if pending:
            lines = [f"- {r.get('title')}: {r['when']}{' (overdue)' if r['state'] == 'overdue' else ''}" for r in pending]
            message = "Here is your agenda:\n" + "\n".join(lines)
        else:
            message = "Your agenda is empty."
        self._stream(message, workflow_id, request_id)
        return message, f"Reminder Engine: Listed {len(pending)} open reminders"

    def _handle_briefing(self, raw_data: dict, workflow_id: str, request_id: str):
        message = raw_data["briefing"]["message"]
        self._stream(message, workflow_id, request_id)
        return message, None

    def _handle_notes(self, raw_data: dict, workflow_id: str, request_id: str):
        found = raw_data["notes"]
        if found:
            message = "This is what I found in your notes:\n\n" + "\n\n".join(
                f"{n['file']}{' (' + n['heading'] + ')' if n['heading'] else ''}:\n{n['text']}" for n in found)
        elif notes.folders():
            message = "I found nothing about that in your notes."
        else:
            message = "Notes search is off. To turn it on, put the full path of your notes folder in JARVIS_NOTES_DIRS in jarvis/.env and restart Jarvis."
        self._stream(message, workflow_id, request_id)
        return message, f"Notes: {len(found)} matching passages" if found else None

    def _handle_open(self, raw_data: dict, workflow_id: str, request_id: str):
        names = list(launcher.approved())
        if raw_data["card"]:
            message = "Click Open to confirm."
        elif names:
            message = f"I can only open what is on your list: {', '.join(names)}."
        else:
            message = "I can only open what is on your list, and it is empty. Add to JARVIS_OPEN_LIST in jarvis/.env and restart Jarvis."
        self._stream(message, workflow_id, request_id)
        return message, None

    def _handle_mission(self, raw_data: dict, workflow_id: str, request_id: str):
        mission = raw_data.get("created_mission", {})
        title = mission.get("title", "Mission")
        tasks = mission.get("tasks", [])
        if mission.get("already_exists"):
            done = sum(1 for t in tasks if t.get("completed"))
            message = f"You already have **{title}** in your Missions panel, with {done} of {len(tasks)} tasks done. I didn't create a second one."
            self._stream(message, workflow_id, request_id)
            return message, f"Mission Engine: '{title}' already exists"
        action_taken = f"Mission Engine: Initialized '{title}' with {len(tasks)} tasks"

        task_numbered_list = "\n".join(f"{i+1}. {t.get('text')}" for i, t in enumerate(tasks))
        message = (
            f"I've created the mission **{title}** with these tasks:\n\n"
            f"{task_numbered_list}\n\n"
            + ("You can tick them off in the Missions panel." if mission.get("planned_by_ai") else
               "These are general starter steps, because no AI model is available to plan your goal in detail. You can tick them off in the Missions panel.")
        )
        self._stream(message, workflow_id, request_id)
        return message, action_taken

    def _handle_chat(self, prompt: str, workflow_id: str, request_id: str):
        """Reached for greetings, and when the AI model gave no answer."""
        if is_small_talk(prompt):
            message = "JARVIS online and standing by. How can I help you?"
        else:
            message = ai_provider.problem() or f"The AI model gave no usable answer. Please try again. {ai_provider.STILL_WORKS}"
            if is_change_request(prompt):
                message += " You can change saved items in the Agenda, Missions and Memory panels."
        self._stream(message, workflow_id, request_id)
        return message, None

    def _handle_assistant(self, raw_data: dict, workflow_id: str, request_id: str):
        self._stream(raw_data["message"], workflow_id, request_id)
        return raw_data["message"], "\n".join(raw_data["actions"]) or None

    def handle_data(self, workflow_id: str, request_id: str, intent: str, prompt: str, raw_data: dict) -> dict:
        """Writes the reply and returns the final payload."""
        self.publish_event("RESPONSE_SYNTHESIS", workflow_id, request_id, {"message": "Synthesizing UI response payload..."})

        stats = raw_data.get("stats") or {}
        message = ""
        route = intent
        action_taken = None

        if intent == "TOOL_FAILURE":
            message, action_taken = self._handle_tool_failure(raw_data, workflow_id, request_id)
        elif intent == "SYSTEM":
            message, action_taken = self._handle_system(raw_data, workflow_id, request_id)
        elif intent == "MEMORY_STORE":
            message, action_taken = self._handle_memory_store(raw_data, workflow_id, request_id)
        elif intent == "MEMORY_RECALL":
            message, action_taken = self._handle_memory_recall(raw_data, workflow_id, request_id)
        elif intent == "REMINDER":
            message, action_taken = self._handle_reminder(raw_data, workflow_id, request_id)
        elif intent == "MISSION":
            message, action_taken = self._handle_mission(raw_data, workflow_id, request_id)
        elif intent == "AGENDA":
            message, action_taken = self._handle_agenda(raw_data, workflow_id, request_id)
        elif intent == "BRIEFING":
            message, action_taken = self._handle_briefing(raw_data, workflow_id, request_id)
        elif intent == "NOTES":
            message, action_taken = self._handle_notes(raw_data, workflow_id, request_id)
        elif intent == "OPEN":
            message, action_taken = self._handle_open(raw_data, workflow_id, request_id)
        elif intent == "ASSISTANT":
            message, action_taken = self._handle_assistant(raw_data, workflow_id, request_id)
        elif intent == "QUESTION":
            message = raw_data["question"]
            self._stream(message, workflow_id, request_id)
        else:
            message, action_taken = self._handle_chat(prompt, workflow_id, request_id)

        return {
            "status": "success",
            "message": message,
            "gpuLoad": stats.get("gpuLoad"),
            "cpuLoad": stats.get("cpuLoad"),
            "ramLoad": stats.get("ramLoad"),
            "diskLoad": stats.get("diskLoad"),
            "route": route,
            "temperature": stats.get("temperature"),
            "sync_active": True,
            "action_taken": action_taken,
            "model": raw_data.get("model"),
            "confirm": raw_data.get("card"),
            # These answers must not reach an AI provider with a later question
            "local_only": intent == "BRIEFING" or (intent == "NOTES" and not notes.may_go_to_cloud()),
        }
