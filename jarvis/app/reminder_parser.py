"""Reads a reminder from plain language, with rules that run on this computer."""
import re
from datetime import datetime, timedelta

from app.reminder_store import InvalidReminder
from app.reminder_time import MONTHS, WEEKDAYS, parse_clock, scheduled_for
from app.router import strip_politeness

DEFAULT_TIME = "12:00"

_DAYS = "|".join(WEEKDAYS)
_MONTH = "|".join(f"{m}|{m[:3]}" for m in MONTHS) + "|Sept"
_CLOCK = r"noon|midnight|\d{1,2}:\d{2}\s*(?:[ap]\.?m\b\.?)?|\d{1,2}\s*[ap]\.?m\b\.?"
_PART_OF_DAY = {"morning": "08:00", "afternoon": "14:00", "evening": "18:00", "night": "21:00"}


def _month_name(text: str) -> str:
    return next(m for m in MONTHS if m.lower().startswith(text[:3].lower()))


def _bare_hour(text: str) -> str | None:
    """'at 5' means 5 PM and 'at 9' means 9 AM; 13 to 23 are read as written."""
    hour = int(text)
    if hour > 23:
        return None
    return f"{hour + 12 if 1 <= hour <= 6 else hour:02d}:00"


def extract_schedule(text: str, now: datetime) -> tuple:
    """Finds the time and day in the text.

    Returns (schedule, the text without it). In the schedule, "time" and "day" are None
    when not given, and "found" tells whether anything was given at all.
    """
    found = {"type": "one-time", "time": None, "day": None, "found": False}

    def take(pattern):
        nonlocal text
        match = re.search(pattern, text, re.I)
        if match:
            text = f"{text[:match.start()]} {text[match.end():]}"
            found["found"] = True
        return match

    # "in 10 minutes", "in half an hour", "in 2 days"
    match = take(r"\bin\s+(?:(half)\s+an?\s+|(\d{1,3})\s+|an?\s+)(minute|min|hour|hr|day|week)s?\b")
    if match:
        amount = 0.5 if match.group(1) else int(match.group(2) or 1)
        unit = {"min": "minutes", "hou": "hours", "hr": "hours", "day": "days", "wee": "weeks"}[match.group(3).lower()[:3]]
        moment = now + timedelta(**{unit: amount})
        found["day"] = moment.date().isoformat()
        if unit in ("minutes", "hours"):
            found["time"] = moment.strftime("%H:%M")
            return found, text

    match = take(rf"\b(?:at|by|around|@)?\s*\b({_CLOCK})(?!\w)")
    if match:
        found["time"] = parse_clock(match.group(1))
        found["bad_time"] = found["time"] is None
    else:
        match = take(r"\b(?:at|by)\s+(\d{1,2})(?![\w:.])(?:\s*o'?clock\b)?")
        if match:
            found["time"] = _bare_hour(match.group(1))
            found["bad_time"] = found["time"] is None

    part = None
    match = take(rf"\bevery\s+({_DAYS})s?\b(?:\s+(morning|afternoon|evening|night)\b)?")
    if match:
        found["type"], found["day"], part = "weekly", match.group(1).capitalize(), match.group(2)
    else:
        match = take(r"\bevery\s*day\b|\bdaily\b|\bevery\s+(morning|afternoon|evening|night)\b")
        if match:
            found["type"], part = "daily", match.group(1)
    if not match and not found["day"]:
        match = take(r"\b(?:the\s+)?day after tomorrow\b")
        if match:
            found["day"] = (now.date() + timedelta(days=2)).isoformat()
        else:
            match = take(r"\b(tomorrow|today|tonight|this)\b(?:\s+(morning|afternoon|evening|night)\b)?"
                         if re.search(r"\b(?:tomorrow|today|tonight|this\s+(?:morning|afternoon|evening|night))\b", text, re.I)
                         else r"(?!)")
            if match:
                word = match.group(1).lower()
                found["day"] = "tomorrow" if word == "tomorrow" else "today"
                part = "night" if word == "tonight" else match.group(2)
    if not match and not found["day"]:
        match = take(rf"\b(?:on|next|this|coming)\s+({_DAYS})\b")
        if match:
            found["day"] = match.group(1).capitalize()
    if not match and not found["day"]:
        match = take(rf"\b(?:on\s+)?(?:the\s+)?(?:({_MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?|(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH}))\b(?:,?\s+(\d{{4}})\b)?")
        if match:
            month = _month_name(match.group(1) or match.group(4))
            year = f" {match.group(5)}" if match.group(5) else ""
            found["day"] = f"{month} {int(match.group(2) or match.group(3))}{year}"
        else:
            match = take(r"\b(?:on\s+)?(\d{4}-\d{2}-\d{2})\b")
            if match:
                found["day"] = match.group(1)
    if part and not found["time"]:
        found["time"] = _PART_OF_DAY[part.lower()]
    return found, text


def clean_title(text: str) -> str:
    """What is left once the request words and the schedule are gone."""
    text = re.sub(r"\s+", " ", text).strip(" ,.;!?")
    text = re.sub(r"^.*?\bremind me\b\s*", "", text, flags=re.I)
    text = re.sub(r"^(?:schedule|remember to|(?:add|set(?: up)?|create|make|give me|schedule|(?:i|we)(?:'d| would)? (?:need|want|like)|can i (?:have|get))\s+(?:a |an |another |the |new )*reminder)\b\s*", "", text, flags=re.I)
    text = re.sub(r"^(?:new )?reminder\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"^(?:a |the )?reminder\s+(?=to|for|about)", "", text, flags=re.I)
    text = re.sub(r"^i have (?:an? )?", "", text, flags=re.I)
    while True:
        shorter = re.sub(r"^(?:to|for|at|on|every|about|that|and)\s+|\s+(?:to|for|at|on|every|by|and)$", "", text, flags=re.I).strip(" ,.;")
        if shorter == text:
            return text
        text = shorter


def deterministic_parse(prompt: str, now: datetime = None) -> dict:
    now = now or datetime.now()
    schedule, rest = extract_schedule(strip_politeness(prompt), now)
    return {"title": clean_title(rest) or "take action", **_with_default_time(schedule, now)}


def _with_default_time(schedule: dict, now: datetime) -> dict:
    time = schedule["time"]
    if not time and schedule["day"] == "today":
        later = now + timedelta(hours=1)
        time = later.strftime("%H:%M") if later.date() == now.date() else "23:59"
    return {"type": schedule["type"], "time": time or DEFAULT_TIME, "day": schedule["day"]}


def has_impossible_time(prompt: str) -> bool:
    """True for 'at 25:99', which must not quietly become noon."""
    return extract_schedule(prompt, datetime.now())[0].get("bad_time", False)


def parse_when(text: str, now: datetime = None) -> dict | None:
    """Reads only a schedule, such as 'every Sunday at 9 AM'. None when it isn't one."""
    now = now or datetime.now()
    schedule = _only_schedule(text, now)
    return _with_default_time(schedule, now) if schedule else None


def _only_schedule(text: str, now: datetime) -> dict | None:
    if re.match(rf"\s*(?:{_DAYS})\b", text, re.I):  # "Friday at 5 PM"
        text = f"on {text}"
    schedule, rest = extract_schedule(text, now)
    return None if schedule.get("bad_time") or not schedule["found"] or clean_title(rest) else schedule


def when_updates(rem: dict, text: str, now: datetime = None) -> dict | None:
    """What a schedule in words changes in a saved reminder. None when it isn't one.

    A time alone, such as "7 PM", keeps the day. A day alone keeps the time.
    """
    now = now or datetime.now()
    schedule = _only_schedule(text, now)
    if schedule is None:
        return None
    updates = {"time": schedule["time"]} if schedule["time"] else {}
    rtype, day = schedule["type"], schedule["day"]
    if rtype != "one-time" or day:
        if rem.get("type") == "weekly" and day in WEEKDAYS:
            rtype = "weekly"  # "on Friday" moves a weekly reminder to another day of the week
        elif rem.get("type") in ("daily", "weekly") and rtype == "one-time":
            raise InvalidReminder("This reminder repeats, and a single day would end that. Give only the time, such as \"7 PM\", or \"every Friday at 7 PM\". For one day, add a new reminder.")
        updates.update(type=rtype, day=day)
    elif (rem.get("type") or "one-time") == "one-time" and (scheduled_for(rem) or now) < now:
        updates.update(type="one-time", day=None)  # it is over: the next time this clock time comes
    return updates
