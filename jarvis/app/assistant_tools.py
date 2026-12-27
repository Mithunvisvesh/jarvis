"""What the AI may do. It can only call what is listed here, with checked values.

Nothing here deletes, opens, runs or sends anything. A deletion only puts up a card that
the user has to click.
"""
import json
import re
from datetime import datetime

from app import confirmations, launcher, notes
from app.memory_store import add_fact, add_mission, find_facts, load_memory, load_missions, set_task_done
from app.reminder_parser import parse_when, when_updates
from app.reminder_store import (
    InvalidReminder, add_reminder, list_reminders, load_reminders, snooze_reminder, update_reminder)
from app.reminder_time import describe, with_state
from tools.mcp_client import call_mcp_tool

MAX_CHANGES = 6


class ToolError(Exception):
    """Told to the model, so that it can correct itself."""


def _text(value, name: str, limit: int = 300) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"{name} must be a non-empty text.")
    return value.strip()[:limit]


def _bool(value, name: str) -> bool:
    if not isinstance(value, bool):
        raise ToolError(f"{name} must be true or false.")
    return value


def _pick(items: list, ref, kind: str) -> dict:
    """Finds an item by its ID or the short form of it that the model was shown."""
    ref = str(ref or "").strip()
    found = [i for i in items if len(ref) >= 8 and i["id"].startswith(ref)]
    if len(found) != 1:
        raise ToolError(f"There is no {kind} with the ID {ref[:40]!r}. List the {kind}s to get the right ID.")
    return found[0]


def _short(item: dict) -> str:
    return item["id"][:8]


BAD_WHEN = "I can't read that time. Use forms like \"tomorrow at 5 PM\", \"2026-12-31 at 09:00\", \"every Sunday at 9 AM\", \"daily at 8 PM\" or \"in 20 minutes\"."


def _same_words(title: str) -> set:
    """'Water the plants' and 'water plants reminder' mean the same thing."""
    words = set(re.split(r"[\s.,!?;:()-]+", title.lower())) - {""}
    return words - {"a", "an", "the", "my", "to", "for", "reminder"} or words


def _schedule(when: str) -> dict:
    parsed = parse_when(_text(when, "when"))
    if parsed is None:
        raise ToolError(BAD_WHEN)
    return parsed


class Toolbox:
    """The tools for one message. The same call with the same values is only carried out once."""

    def __init__(self, message_id: str, on_event=lambda event_type, data: None):
        self._message_id = message_id
        self._on_event = on_event
        self._results = {}
        self._changes = 0
        self.done = []      # what was changed, in words for the user
        self.card = None    # a deletion that waits for the user
        self.stats = None

    def run(self, name: str, arguments: str) -> str:
        """Carries out one call and returns what the model gets to see."""
        try:
            args = json.loads(arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError
        except ValueError:
            return json.dumps({"error": "The arguments must be one JSON object."})
        if name not in TOOLS:
            return json.dumps({"error": f"There is no tool called {str(name)[:60]!r}."})
        method, _, parameters, required = TOOLS[name]
        # Models often send null for something they leave out
        args = {k: v for k, v in args.items() if v is not None}
        problem = [k for k in args if k not in parameters] or [k for k in required if k not in args]
        if problem:
            return json.dumps({"error": f"Wrong or missing values: {', '.join(map(str, problem))[:200]}."})
        key = (name, json.dumps(args, sort_keys=True))
        if key in self._results:
            return self._results[key]
        self._on_event("TOOL_START", {"tool": name, "message": f"Using {name}"})
        try:
            result = json.dumps(getattr(self, method)(**args), ensure_ascii=False, default=str)
        except (ToolError, InvalidReminder) as e:
            return json.dumps({"error": str(e)}, ensure_ascii=False)
        except Exception as e:
            self._on_event("TOOL_ERROR", {"tool": name, "error": type(e).__name__})
            return json.dumps({"error": "That did not work. Tell the user it was not saved."})
        self._on_event("TOOL_COMPLETE", {"tool": name})
        if not method.startswith("_get"):  # a list must be fresh after a change
            self._results[key] = result
        return result

    def _change(self, event: str, change, sentence):
        """Carries out a change and notes it. `sentence` gets the result and says what happened."""
        if self._changes >= MAX_CHANGES:
            raise ToolError("Too many changes for one message. Tell the user what is done and what is left.")
        result = change()
        self._changes += 1
        words = sentence(result)
        self.done.append(words)
        self._on_event(event, {"message": words})
        return result

    # Reading

    def _get_memories(self, query):
        return [{"id": _short(f), "fact": f["fact"], "saved": str(f.get("created_at", ""))[:10]}
                for f in find_facts(_text(query, "query"), limit=6)]

    def _get_stats(self):
        self.stats = call_mcp_tool("get_system_stats")
        return {**self.stats, "note": "Loads in percent, temperature in Celsius. null means this computer can't report it."}

    def _get_reminders(self):
        items = [r for r in list_reminders() if r["state"] != "done"]
        items.sort(key=lambda r: r["due_at"] or "9")
        return [{"id": _short(r), "title": r.get("title"), "when": r["when"], "state": r["state"]} for r in items[:30]]

    def _get_missions(self):
        return [{"id": _short(m), "title": m["title"],
                 "tasks": [{"id": _short(t), "text": t.get("text"), "done": bool(t.get("completed"))} for t in m["tasks"]]}
                for m in load_missions()[-10:]]

    def _get_notes(self, query):
        if not notes.may_go_to_cloud():
            raise ToolError("The user has not allowed notes to be sent to you.")
        return notes.search(_text(query, "query"), limit=4) or "Nothing found."

    # Changing

    def _add_reminder(self, title, when):
        title, schedule = _text(title, "title", 200), _schedule(when)
        # The source stops a second copy if the same message is ever worked on again
        source = f"{self._message_id}:{title.lower()}:{sorted(schedule.items(), key=str)}"
        twin = next((r for r in load_reminders() if r.get("status") != "completed" and r.get("source_id") != source
                     and _same_words(r["title"]) == _same_words(title)), None)
        if twin:
            raise ToolError(f"Nothing was added. There is already a reminder \"{twin['title']}\" ({describe(twin, datetime.now())}) with the ID {_short(twin)}. "
                            "To move it, use change_reminder. If the user clearly wants a second one, give it a title that tells them apart.")
        rem = self._change(
            "REMINDER_CREATED",
            lambda: add_reminder(title, schedule["type"], schedule["time"], schedule["day"], source_id=source),
            lambda rem: f"Added the reminder \"{title}\" for {describe(rem, datetime.now())}.")
        return {"id": _short(rem), "saved": title, "when": describe(rem, datetime.now())}

    def _change_reminder(self, id, title=None, when=None):
        rem = _pick(load_reminders(), id, "reminder")
        updates = {}
        if title is not None:
            updates["title"] = _text(title, "title", 200)
        if when is not None:
            schedule = when_updates(rem, _text(when, "when"))
            if schedule is None:
                raise ToolError(BAD_WHEN)
            updates.update(schedule)
        if not updates:
            raise ToolError("Give a new title or a new time.")
        changed = self._change(
            "REMINDER_UPDATED", lambda: update_reminder(rem["id"], updates),
            lambda new: f"Changed the reminder \"{new['title']}\": {describe(new, datetime.now())}.")
        return {"id": _short(changed), "title": changed["title"], "when": describe(changed, datetime.now())}

    def _finish_reminder(self, id, done):
        rem = _pick(load_reminders(), id, "reminder")
        done = _bool(done, "done")
        self._change(
            "REMINDER_UPDATED", lambda: update_reminder(rem["id"], {"status": "completed" if done else "pending"}),
            lambda _: f"{'Ticked off' if done else 'Reopened'} the reminder \"{rem['title']}\".")
        return {"title": rem["title"], "done": done}

    def _snooze(self, id, minutes):
        rem = _pick(load_reminders(), id, "reminder")
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            raise ToolError("minutes must be a whole number.")
        until = self._change(
            "REMINDER_UPDATED", lambda: snooze_reminder(rem["id"], minutes),
            lambda _: f"Snoozed \"{rem['title']}\" for {minutes} minutes.")
        return {"title": rem["title"], "next_alert": with_state(until, datetime.now())["due_at"]}

    def _add_mission(self, title, tasks):
        title = _text(title, "title", 80)
        if not isinstance(tasks, list) or not 1 <= len(tasks) <= 10:
            raise ToolError("tasks must be a list of 1 to 10 short texts.")
        tasks = [_text(t, "task", 200) for t in tasks]
        full = title if title.lower().startswith("mission:") else f"Mission: {title}"
        if any(m["title"].lower() == full.lower() for m in load_missions()):
            raise ToolError(f"There is already a mission called {full!r}.")
        mission = self._change(
            "MISSION_CREATED", lambda: add_mission(full, title, tasks),
            lambda _: f"Created \"{full}\" with {len(tasks)} tasks.")
        return {"id": _short(mission), "title": full}

    def _finish_task(self, mission_id, task_id, done):
        mission = _pick(load_missions(), mission_id, "mission")
        task = _pick(mission["tasks"], task_id, "task")
        done = _bool(done, "done")
        self._change(
            "MISSION_UPDATED", lambda: set_task_done(mission["id"], task["id"], done),
            lambda _: f"{'Ticked off' if done else 'Reopened'} \"{task['text']}\" in {mission['title']}.")
        return {"task": task["text"], "done": done}

    def _remember(self, fact):
        fact = _text(fact, "fact", 500)
        stored = self._change(
            "MEMORY_STORED", lambda: add_fact(fact),
            lambda f: f"Already knew: \"{f['fact']}\"." if f["status"] == "acknowledged" else f"Remembered: \"{fact}\".")
        return {"saved": stored["fact"], "was_already_known": stored["status"] == "acknowledged"}

    def _ask_to_delete(self, kind, id):
        if self.card:
            raise ToolError("Only one card at a time. Tell the user to click the first one.")
        if kind == "reminder":
            item = _pick(load_reminders(), id, kind)
        elif kind == "mission":
            item = _pick(load_missions(), id, kind)
        elif kind == "memory":
            item = _pick(load_memory()["facts"], id, kind)
        else:
            raise ToolError("kind must be reminder, mission or memory.")
        self.card = confirmations.ask_to_delete(kind, item["id"], item.get("title") or item.get("fact"))
        return {"deleted": False, "note": "A card with a Delete button is now on screen. Nothing is deleted until the user clicks it. Say so."}

    def _ask_to_open(self, name):
        if self.card:
            raise ToolError("Only one card at a time. Tell the user to click the first one.")
        items = launcher.approved()
        name = " ".join(_text(name, "name").lower().split())
        if name not in items:
            raise ToolError(f"Only these are on the user's list: {', '.join(items) or 'nothing'}.")
        self.card = confirmations.ask_to_open(name, items[name])
        return {"opened": False, "note": "A card with an Open button is now on screen. Nothing opens until the user clicks it. Say so."}


_ID = {"type": "string", "description": "The ID from the list"}
_DONE = {"type": "boolean", "description": "true to tick it off, false to open it again"}
_WHEN = {"type": "string", "description": "In words: \"tomorrow at 5 PM\", \"2026-12-31 at 09:00\", \"every Sunday at 9 AM\", \"daily at 8 PM\", \"in 20 minutes\""}

# name: (method, description, parameters, required)
TOOLS = {
    "search_memory": ("_get_memories", "Search what the user asked Jarvis to remember.",
                      {"query": {"type": "string", "description": "A few key words"}}, ["query"]),
    "search_notes": ("_get_notes", "Search the user's own notes. Name the file you used.",
                     {"query": {"type": "string", "description": "A few key words"}}, ["query"]),
    "get_system_stats": ("_get_stats", "Current CPU, RAM, disk and GPU load of this computer.", {}, []),
    "list_reminders": ("_get_reminders", "List the open reminders with their IDs.", {}, []),
    "add_reminder": ("_add_reminder", "Add a reminder.", {"title": {"type": "string"}, "when": _WHEN}, ["title", "when"]),
    "change_reminder": ("_change_reminder", "Change the title or time of a reminder. A time alone keeps the day.",
                        {"id": _ID, "title": {"type": "string"}, "when": _WHEN}, ["id"]),
    "finish_reminder": ("_finish_reminder", "Tick a reminder off, or open it again.", {"id": _ID, "done": _DONE}, ["id", "done"]),
    "snooze_reminder": ("_snooze", "Alert again some minutes from now.",
                        {"id": _ID, "minutes": {"type": "integer"}}, ["id", "minutes"]),
    "list_missions": ("_get_missions", "List the missions and their tasks with IDs.", {}, []),
    "add_mission": ("_add_mission", "Create a mission: a goal split into tasks.",
                    {"title": {"type": "string", "description": "2 to 5 words"},
                     "tasks": {"type": "array", "items": {"type": "string"}, "description": "3 to 7 concrete steps"}}, ["title", "tasks"]),
    "finish_task": ("_finish_task", "Tick a mission task off, or open it again.",
                    {"mission_id": _ID, "task_id": _ID, "done": _DONE}, ["mission_id", "task_id", "done"]),
    "remember": ("_remember", "Save a fact, only when the user asks to remember something.",
                 {"fact": {"type": "string", "description": "One clear sentence"}}, ["fact"]),
    "ask_to_delete": ("_ask_to_delete", "Ask the user to confirm deleting one item. This does not delete it.",
                      {"kind": {"type": "string", "enum": ["reminder", "mission", "memory"]}, "id": _ID}, ["kind", "id"]),
    "ask_to_open": ("_ask_to_open", "Ask the user to confirm opening one thing from their list. This does not open it.",
                    {"name": {"type": "string"}}, ["name"]),
}


def definitions() -> list:
    """The tools the model is told about. Notes and opening things are left out unless the user set them up."""
    left_out = set()
    if not (notes.may_go_to_cloud() and notes.folders()):
        left_out.add("search_notes")
    names = list(launcher.approved())
    if not names:
        left_out.add("ask_to_open")
    tools = [{"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": parameters, "required": required},
    }} for name, (_, description, parameters, required) in TOOLS.items() if name not in left_out]
    for tool in tools:
        if tool["function"]["name"] == "ask_to_open":
            tool["function"]["parameters"]["properties"] = {"name": {"type": "string", "enum": names}}
    return tools
