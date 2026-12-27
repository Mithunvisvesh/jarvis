import os
import uuid
import threading
from datetime import datetime, timedelta

from app.config import DATA_DIR
from app.reminder_time import TYPES, WEEKDAYS, is_done, is_due, occurrences, parse_clock, resolve_date, turn_to_tick, with_state
from app.storage import read_json, write_json

REMINDERS_FILE = os.path.join(DATA_DIR, "reminders.json")
_reminder_lock = threading.RLock()

class InvalidReminder(ValueError):
    """The reminder can't be saved as given. The message says why, for the user."""

def _is_reminder_store(data) -> bool:
    return isinstance(data, list) and all(isinstance(r, dict) for r in data)

def load_reminders() -> list:
    with _reminder_lock:
        reminders = read_json(REMINDERS_FILE, [], _is_reminder_store)
        without_id = [r for r in reminders if "id" not in r]
        for r in without_id:
            r["id"] = str(uuid.uuid4())
        if without_id:
            save_reminders(reminders)
        return reminders

def save_reminders(reminders: list):
    with _reminder_lock:
        write_json(REMINDERS_FILE, reminders)

def list_reminders(now: datetime = None) -> list:
    """Every reminder with its current state (see reminder_time.with_state)."""
    now = now or datetime.now()
    return [with_state(r, now) for r in load_reminders()]

def _schedule(rtype: str, time: str, day: str | None, now: datetime) -> dict:
    """Checks a schedule and returns it in the saved form."""
    clock = parse_clock(time)
    if not clock:
        raise InvalidReminder(f"\"{time}\" is not a time I understand. Try \"5:00 PM\" or \"17:00\".")
    rtype = rtype or "one-time"
    if rtype not in TYPES:
        raise InvalidReminder("The type must be one-time, daily or weekly.")
    if rtype == "daily":
        return {"type": rtype, "time": clock, "day": None, "date": None}
    if rtype == "weekly":
        weekday = str(day or "").strip().capitalize()
        if weekday not in WEEKDAYS:
            raise InvalidReminder("A weekly reminder needs a day of the week.")
        return {"type": rtype, "time": clock, "day": weekday, "date": None}
    date = resolve_date(day, clock, now)
    if date is None:
        raise InvalidReminder(f"\"{day}\" is not a day I understand. Try \"tomorrow\" or \"July 6\".")
    if datetime.fromisoformat(f"{date.isoformat()}T{clock}") < now.replace(second=0, microsecond=0):
        raise InvalidReminder("That time has already passed.")
    return {"type": rtype, "time": clock, "day": day, "date": date.isoformat()}

def add_reminder(title: str, rtype: str, time: str, day: str = None, source_id: str = None, now: datetime = None) -> dict:
    """Saves a reminder. A second call with the same source_id returns the first reminder."""
    now = now or datetime.now()
    title = (title or "").strip()
    if not title:
        raise InvalidReminder("What should I remind you about?")
    schedule = _schedule(rtype, time, day, now)
    with _reminder_lock:
        reminders = load_reminders()
        if source_id:
            for rem in reminders:
                if rem.get("source_id") == source_id:
                    return rem
        new_rem = {
            "id": str(uuid.uuid4()),
            "title": title[:200],
            **schedule,
            "created_at": now.isoformat(),
            "status": "pending"
        }
        if source_id:
            new_rem["source_id"] = source_id
        reminders.append(new_rem)
        save_reminders(reminders)
        return new_rem

def update_reminder(reminder_id: str, updates: dict, now: datetime = None) -> dict | None:
    """Changes the title, schedule or status. Returns None when there is no such reminder."""
    now = now or datetime.now()
    updates = dict(updates)
    with _reminder_lock:
        reminders = load_reminders()
        for rem in reminders:
            if rem["id"] != reminder_id:
                continue
            if "title" in updates:
                updates["title"] = updates["title"].strip()[:200]
                if not updates["title"]:
                    raise InvalidReminder("What should I remind you about?")
            if updates.keys() & {"type", "time", "day"}:
                rtype = updates.get("type") or rem.get("type")
                # A new time keeps the day that was already worked out
                day = updates["day"] if "day" in updates else (rem.get("day") if rtype == "weekly" else rem.get("date") or rem.get("day"))
                updates.update(_schedule(rtype, updates.get("time") or rem.get("time"), day, now))
                updates.update(status="pending", done_for=None, dismissed_at=None, snoozed_until=None)
            elif "status" in updates:
                done = updates.pop("status") == "completed"
                if (rem.get("type") or "one-time") == "one-time":
                    updates["status"] = "completed" if done else "pending"
                else:  # a daily or weekly reminder is done for now, not for good
                    updates["status"] = "pending"
                    if done and not is_done(rem, now):  # a second click must not tick off the next turn too
                        turn = turn_to_tick(rem, now)
                        updates["done_for"] = turn.isoformat() if turn else None
                    elif not done:
                        updates["done_for"] = None
                updates["snoozed_until"] = None
            rem.update(updates)
            save_reminders(reminders)
            return rem
        return None

def snooze_reminder(reminder_id: str, minutes: int, now: datetime = None) -> dict | None:
    """Alerts again in this many minutes, counted from now."""
    now = now or datetime.now()
    if not 1 <= minutes <= 7 * 24 * 60:
        raise InvalidReminder("Snooze between 1 minute and 7 days.")
    until = (now + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
    fields = {"snoozed_until": until.isoformat(), "status": "pending"}
    for rem in load_reminders():
        if rem["id"] == reminder_id and (rem.get("done_for") or "") >= fields["snoozed_until"]:
            last, _ = occurrences({**rem, "snoozed_until": None}, now)
            fields["done_for"] = last.isoformat() if last else None  # it was ticked off early, and is wanted after all
    return _set(reminder_id, fields)

def dismiss_reminder(reminder_id: str, now: datetime = None) -> dict | None:
    """Stops the alert. The reminder stays open in the Agenda."""
    return _set(reminder_id, {"dismissed_at": (now or datetime.now()).isoformat()})

def _set(reminder_id: str, fields: dict) -> dict | None:
    with _reminder_lock:
        reminders = load_reminders()
        for rem in reminders:
            if rem["id"] == reminder_id:
                rem.update(fields)
                save_reminders(reminders)
                return rem
        return None

def delete_reminder(reminder_id: str) -> bool:
    with _reminder_lock:
        reminders = load_reminders()
        initial_len = len(reminders)
        reminders = [rem for rem in reminders if rem["id"] != reminder_id]
        if len(reminders) < initial_len:
            save_reminders(reminders)
            return True
        return False

def get_due_reminders(current_dt=None) -> list:
    """Returns the reminders whose time has come and that nobody has dealt with yet."""
    now = (current_dt or datetime.now()).replace(tzinfo=None)
    return [with_state(r, now) for r in load_reminders() if is_due(r, now)]

def clear_reminders():
    with _reminder_lock:
        write_json(REMINDERS_FILE, [])
