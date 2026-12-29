import logging
import asyncio
import json
import os
import html as html_lib
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ValidationError
from fastapi import FastAPI, Query, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
from dotenv import load_dotenv

# Load local environment variables
load_dotenv()

# These read the environment, so they come after load_dotenv
from app import ai_provider, confirmations, notes
from app.briefing import build_briefing
from app.chat_service import ChatRun, MessageIdReused, SessionBusy, chat_service, to_sse
from app.event_bus import global_event_bus
from app.trace_store import load_traces, clear_traces
from app.memory_store import load_memory, delete_fact, load_missions, toggle_mission_task, delete_mission, clear_memory_store, clear_facts
from app.reminder_parser import deterministic_parse, has_impossible_time, parse_when, when_updates
from app.reminder_store import (
    InvalidReminder, load_reminders, list_reminders, add_reminder, update_reminder, snooze_reminder,
    dismiss_reminder, delete_reminder, get_due_reminders, clear_reminders)
from app.reminder_time import with_state
from tools.mcp_server import McpError, error_reply, handle_mcp_http, parse_message
from tools.telemetry_server import get_system_stats
from app.demo_data import load_demo_data
from app.mission_planner import create_mission
from app.local_guard import LocalGuard, allowed_origins
from app.storage import StorageError, backup_stores

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="JARVIS IPC Bridge")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Added last, so it runs first
app.add_middleware(LocalGuard)

@app.exception_handler(StorageError)
async def storage_error_handler(request, exc: StorageError):
    logger.error(f"Storage error: {exc}")
    return JSONResponse({"detail": str(exc)}, status_code=503)


class RecentMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str
    local_only: bool = False

class JarvisRequest(BaseModel):
    prompt: str
    user_id: str = "default_user"
    session_id: str = "default_session"
    message_id: str | None = None
    recent_messages: list[RecentMessage] = []

class MissionCreateRequest(BaseModel):
    goal: str

class JarvisResponse(BaseModel):
    status: str
    message: str
    cpuLoad: int | None
    ramLoad: int | None
    diskLoad: int | None
    gpuLoad: int | None
    route: str
    temperature: int | None = None
    sync_active: bool = True
    action_taken: str | None = None
    # True: neither this answer nor its question may be sent to an AI provider later
    local_only: bool = False
    model: str | None = None     # which AI model answered; None when the rules did
    confirm: dict | None = None  # a deletion that waits for a click
    # For backward compatibility
    cpu_load: int | None = None
    ram_load: int | None = None
    disk_load: int | None = None
    gpu_load: int | None = None

def start_run(request: JarvisRequest) -> ChatRun:
    history = [{"role": m.role, "text": m.text} for m in request.recent_messages if not m.local_only]
    try:
        return chat_service.start(
            request.prompt, request.user_id, request.session_id, request.message_id, history)
    except SessionBusy:
        raise HTTPException(status_code=429, detail="Request already in progress for this session.")
    except MessageIdReused:
        raise HTTPException(status_code=409, detail="This message ID was already used for another message.")

@app.post("/api/chat", response_model=JarvisResponse)
async def chat_endpoint(request: JarvisRequest):
    payload = await start_run(request).result()
    try:
        return JarvisResponse(
            **payload,
            cpu_load=payload["cpuLoad"], ram_load=payload["ramLoad"],
            disk_load=payload["diskLoad"], gpu_load=payload["gpuLoad"])
    except ValidationError as e:
        logger.error(f"Response validation failed: {e}")
        raise HTTPException(status_code=422, detail=f"Response validation failed: {str(e)}")

class ResetRequest(BaseModel):
    user_id: str = "default_user"
    session_id: str = "default_session"

@app.post("/clear_session")
@app.post("/api/chat/clear_session")
async def clear_session_endpoint(request: ResetRequest):
    logger.info(f"Clearing session context for user: {request.user_id}, session: {request.session_id}")
    chat_service.forget(request.user_id, request.session_id)
    return {"status": "success", "message": "Session context wiped successfully."}

@app.post("/api/chat/reset")
async def reset_chat_endpoint(request: ResetRequest):
    return await clear_session_endpoint(request)

@app.delete("/api/db/memory")
async def clear_memories_endpoint():
    logger.info("Initiating memories database wipe (facts only).")
    backup = backup_stores("before-memory-wipe")
    clear_facts()
    return {"status": "success", "message": "Facts wiped successfully.", "backup": backup is not None}

@app.delete("/api/db/clear")
async def clear_database_endpoint():
    logger.info("Initiating full backend database wipe (memories, missions, reminders, traces).")
    backup = backup_stores("before-wipe")
    clear_memory_store()
    clear_reminders()
    clear_traces()
    return {"status": "success", "message": "Backend databases wiped successfully.", "backup": backup is not None}


@app.post("/api/demo/load")
async def load_demo_data_endpoint():
    try:
        result = load_demo_data()
        return result
    except StorageError:
        raise
    except Exception as e:
        logger.error(f"Demo load failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to load demo dataset.")

# --- STEP 3: GRAPH EVENT STREAMING ENDPOINT ---
@app.post("/api/chat/stream")
async def chat_stream_endpoint(request: JarvisRequest):
    """Streams strongly-typed agent state transition events in real-time."""
    run = start_run(request)

    async def event_generator():
        async for event in run.follow():
            yield to_sse(run, event)

    return StreamingResponse(event_generator(), media_type="text/event-stream")

# --- STEP 5: CLOUD TRACE VIEWER ENDPOINTS ---
@app.get("/api/traces")
async def get_traces_endpoint():
    return load_traces()

@app.get("/api/traces/{workflow_id}")
async def get_trace_detail_endpoint(workflow_id: str):
    traces = load_traces()
    for t in traces:
        if t["workflow_id"] == workflow_id:
            return t
    raise HTTPException(status_code=404, detail="Trace record not found")

# --- STEP 6: MODEL CONTEXT PROTOCOL (MCP) ROUTE ---
@app.post("/api/mcp")
async def mcp_server_endpoint(request: Request):
    try:
        message = parse_message(await request.body())
    except McpError as e:
        status, reply = 400, error_reply(None, e.error)
    else:
        status, reply = await run_in_threadpool(handle_mcp_http, message, request.headers)
    if reply is None:
        return Response(status_code=status)
    # Not JSONResponse: it fails on half a character ("\ud800") that a client sent and gets back
    return Response(json.dumps(reply), status_code=status, media_type="application/json")

# --- REMINDERS API ENDPOINTS ---
class ReminderCreate(BaseModel):
    title: str
    # Either "when" in plain words ("every Sunday at 9 AM"), or the separate fields
    when: str | None = None
    time: str | None = None
    type: str = "one-time"
    day: str | None = None

class ReminderUpdate(BaseModel):
    when: str | None = None  # in words; replaces time, type and day
    status: Literal["pending", "completed"] | None = None
    title: str | None = None
    time: str | None = None
    type: str | None = None
    day: str | None = None

class SnoozeRequest(BaseModel):
    minutes: int = 10

@app.exception_handler(InvalidReminder)
async def invalid_reminder_handler(request, exc: InvalidReminder):
    return JSONResponse({"detail": str(exc)}, status_code=422)

def reminder_or_404(rem: dict | None) -> dict:
    if rem is None:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return with_state(rem, datetime.now())

def schedule_from(when: str) -> dict:
    schedule = parse_when(when)
    if schedule is None:
        raise unreadable(when)
    return schedule

def unreadable(when: str) -> InvalidReminder:
    return InvalidReminder(f"I can't read \"{when}\" as a time. Try \"tomorrow at 5 PM\" or \"every Sunday at 9 AM\".")

@app.get("/api/reminders")
async def get_reminders_endpoint():
    return list_reminders()

@app.post("/api/reminders")
async def create_reminder_endpoint(reminder: ReminderCreate):
    title, schedule = reminder.title, {"type": reminder.type, "time": reminder.time, "day": reminder.day}
    if not reminder.time:
        if (reminder.when or "").strip():
            schedule = schedule_from(reminder.when)
        else:
            schedule = deterministic_parse(title)
            title = schedule["title"]
            if has_impossible_time(reminder.title):
                raise InvalidReminder("I can't read the time in that. Try \"5:00 PM\".")
    rem = add_reminder(title=title, rtype=schedule["type"], time=schedule["time"], day=schedule["day"])
    return reminder_or_404(rem)

@app.patch("/api/reminders/{reminder_id}")
async def update_reminder_endpoint(reminder_id: str, reminder: ReminderUpdate):
    updates = {k: v for k, v in reminder.model_dump().items() if v is not None}
    when = updates.pop("when", "").strip()
    if when:
        rem = next((r for r in list_reminders() if r["id"] == reminder_id), None)
        schedule = when_updates(reminder_or_404(rem), when)
        if schedule is None:
            raise unreadable(when)
        updates.update(schedule)
    return reminder_or_404(update_reminder(reminder_id, updates))

@app.post("/api/reminders/{reminder_id}/snooze")
async def snooze_reminder_endpoint(reminder_id: str, request: SnoozeRequest):
    return reminder_or_404(snooze_reminder(reminder_id, request.minutes))

@app.post("/api/reminders/{reminder_id}/dismiss")
async def dismiss_reminder_endpoint(reminder_id: str):
    return reminder_or_404(dismiss_reminder(reminder_id))

@app.delete("/api/reminders/{reminder_id}")
async def delete_reminder_endpoint(reminder_id: str):
    success = delete_reminder(reminder_id)
    if not success:
        raise HTTPException(status_code=404, detail="Reminder not found")
    return {"status": "success", "message": "Reminder deleted successfully"}

# --- MEMORY API ENDPOINTS ---
@app.get("/api/memory")
async def get_memory_endpoint():
    return load_memory()

@app.delete("/api/memory/{fact_id}")
async def delete_memory_endpoint(fact_id: str):
    success = delete_fact(fact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory fact not found")
    return {"status": "success", "message": "Memory deleted successfully"}

# --- MISSIONS API ENDPOINTS ---
@app.get("/api/missions")
async def get_missions_endpoint():
    return load_missions()

@app.post("/api/missions")
async def create_mission_endpoint(req: MissionCreateRequest):
    if not req.goal.strip():
        raise HTTPException(status_code=422, detail="The goal is empty.")
    return await asyncio.to_thread(create_mission, req.goal)

@app.post("/api/missions/{mission_id}/tasks/{task_id}/toggle")
async def toggle_mission_task_endpoint(mission_id: str, task_id: str):
    success = toggle_mission_task(mission_id, task_id)
    if not success:
        raise HTTPException(status_code=404, detail="Mission or task not found")
    return {"status": "success", "message": "Task status toggled successfully"}

@app.delete("/api/missions/{mission_id}")
async def delete_mission_endpoint(mission_id: str):
    success = delete_mission(mission_id)
    if not success:
        raise HTTPException(status_code=404, detail="Mission not found")
    return {"status": "success", "message": "Mission deleted successfully"}

@app.get("/api/reminders/due")
async def get_due_reminders_endpoint(current_dt: str | None = Query(None)):
    dt = None
    if current_dt:
        try:
            dt = datetime.fromisoformat(current_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use ISO-8601 format.")
    return get_due_reminders(dt)

@app.get("/api/diagnostics/export")
async def export_diagnostics_endpoint(format: str = Query("json")):
    m_data = load_memory()
    r_data = load_reminders()
    
    export_data = {
        "timestamp": datetime.now().isoformat(),
        "system_status": "ONLINE",
        "database_stats": {
            "total_memories": len(m_data.get("facts", [])),
            "total_reminders": len(r_data)
        },
        "event_bus_subscribers": global_event_bus.stats(),
        "memories": m_data.get("facts", []),
        "reminders": r_data
    }
    
    if format.lower() == "json":
        content = json.dumps(export_data, indent=2, ensure_ascii=False)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=jarvis_diagnostics.json"}
        )
    elif format.lower() in ("pdf", "html"):
        html_content = f"""
        <html>
        <head>
            <title>JARVIS Diagnostics Export</title>
            <style>
                body {{ font-family: monospace; background-color: #050810; color: #00D4FF; padding: 20px; }}
                h1, h2 {{ border-bottom: 1px solid #00D4FF; padding-bottom: 5px; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
                th, td {{ border: 1px solid #00D4FF; padding: 8px; text-align: left; }}
                th {{ background-color: rgba(0, 212, 255, 0.1); }}
                .meta {{ color: #FF0080; margin-bottom: 20px; }}
            </style>
        </head>
        <body>
            <h1>JARVIS CORE DIAGNOSTICS REPORT</h1>
            <div class="meta">GENERATED AT: {export_data["timestamp"]} | SYSTEM: ACTIVE</div>
            
            <h2>DATABASE STATS</h2>
            <table>
                <tr><th>METRIC</th><th>VALUE</th></tr>
                <tr><td>Total Memory Blocks</td><td>{export_data["database_stats"]["total_memories"]}</td></tr>
                <tr><td>Total Scheduled Reminders</td><td>{export_data["database_stats"]["total_reminders"]}</td></tr>
            </table>
            
            <h2>EVENT BUS SUBSCRIBERS</h2>
            <table>
                <tr><th>EVENT TYPE</th><th>SUBSCRIBERS COUNT</th></tr>
        """
        for et, count in export_data["event_bus_subscribers"].items():
            et_escaped = html_lib.escape(str(et))
            html_content += f"<tr><td>{et_escaped}</td><td>{count}</td></tr>"
            
        html_content += """
            </table>
            
            <h2>STORED MEMORIES</h2>
            <table>
                <tr><th>ID</th><th>FACT TEXT</th><th>CREATED AT</th></tr>
        """
        for fact in export_data["memories"]:
            f_id = html_lib.escape(str(fact.get("id", "")))
            f_text = html_lib.escape(str(fact.get("fact", "")))
            f_created = html_lib.escape(str(fact.get("created_at", "")))
            html_content += f"<tr><td>{f_id}</td><td>{f_text}</td><td>{f_created}</td></tr>"
        
        html_content += """
            </table>
            <h2>SCHEDULED REMINDERS</h2>
            <table>
                <tr><th>ID</th><th>TITLE</th><th>TYPE</th><th>TIME</th><th>DAY</th><th>STATUS</th></tr>
        """
        for rem in export_data["reminders"]:
            r_id = html_lib.escape(str(rem.get('id', '')))
            r_title = html_lib.escape(str(rem.get('title', '')))
            r_type = html_lib.escape(str(rem.get('type', '')))
            r_time = html_lib.escape(str(rem.get('time', '')))
            r_day = html_lib.escape(str(rem.get('day') or 'N/A'))
            r_status = html_lib.escape(str(rem.get('status', '')))
            html_content += f"<tr><td>{r_id}</td><td>{r_title}</td><td>{r_type}</td><td>{r_time}</td><td>{r_day}</td><td>{r_status}</td></tr>"
            
        html_content += """
            </table>
            <script>window.onload = function() { window.print(); }</script>
        </body>
        </html>
        """
        return HTMLResponse(content=html_content)
    else:
        raise HTTPException(status_code=400, detail="Unsupported format. Choose 'json' or 'pdf'/'html'.")


@app.get("/api/system/stats")
async def get_system_stats_endpoint():
    """The current readings. A value is null when this computer can't report it."""
    return await asyncio.to_thread(get_system_stats)

@app.get("/api/ai/status")
async def get_ai_status_endpoint():
    return ai_provider.status()

@app.get("/api/notes/status")
async def get_notes_status_endpoint():
    return notes.status()

@app.get("/api/briefing")
async def get_briefing_endpoint():
    return await asyncio.to_thread(build_briefing)

@app.post("/api/confirm/{card_id}")
async def confirm_delete_endpoint(card_id: str):
    """The user clicked Delete or Open on a card. This is the only way either of them happens from the chat."""
    try:
        deleted = await asyncio.to_thread(confirmations.confirm, card_id)
    except (OSError, ValueError) as e:
        if isinstance(e, StorageError):
            raise
        logger.warning(f"An item could not be opened: {type(e).__name__}")
        raise HTTPException(status_code=502, detail="That could not be opened. Check its entry in JARVIS_OPEN_LIST.")
    if deleted is None:
        raise HTTPException(status_code=404, detail="This card is too old or was already used. Ask again.")
    return {"status": "success", "deleted": deleted}

@app.delete("/api/confirm/{card_id}")
async def cancel_delete_endpoint(card_id: str):
    confirmations.cancel(card_id)
    return {"status": "success"}

@app.get("/api/system/welcome")
async def get_dynamic_welcome_endpoint():
    logger.info("Generating dynamic offline-first welcome message.")
    try:
        from app.welcome_helper import ContextBuilder, GreetingGenerator
        
        # 1. Build local context (extremely fast, zero LLM calls)
        context = ContextBuilder.build_context()
        
        # 2. Generate priority-based greeting locally
        greeting = GreetingGenerator.generate_greeting(context)
        
        return {
            "status": "success",
            "greeting": greeting
        }
    except Exception as e:
        logger.error(f"Failed to generate welcome message: {e}")
        return {
            "status": "fallback",
            "greeting": "Hi, Mithun.\n\nWhat can I do for you today?"
        }