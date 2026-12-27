"""When a reminder happens. The only place that turns saved text into dates.

Older saved reminders ("02:00 PM", "tomorrow", no date) are understood as they are.
"""
import re
from datetime import date, datetime, timedelta

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
TYPES = ("one-time", "daily", "weekly")

# A weekly reminder that was missed is only announced for this long
MISSED_WINDOW = timedelta(hours=24)

_CLOCK = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", re.I)


def parse_clock(text) -> str | None:
    """'2 PM', '02:00 PM', '14:00' and 'noon' -> 'HH:MM'. Anything unclear or impossible -> None."""
    cleaned = str(text or "").strip().lower().replace(".", "")
    if cleaned in ("noon", "midnight"):
        return "12:00" if cleaned == "noon" else "00:00"
    match = _CLOCK.fullmatch(cleaned)
    if not match or not (match.group(2) or match.group(3)):
        return None
    hour, minute, half = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if half:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 23 or minute > 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def resolve_date(day, clock: str, created: datetime) -> date | None:
    """The calendar date of a one-time reminder, worked out from the moment it was made."""
    text = str(day or "").strip()
    lowered = text.lower()
    if not text:
        passed = clock < created.strftime("%H:%M")
        return created.date() + timedelta(days=1 if passed else 0)
    if lowered == "today":
        return created.date()
    if lowered == "tomorrow":
        return created.date() + timedelta(days=1)
    if text.capitalize() in WEEKDAYS:
        ahead = (WEEKDAYS.index(text.capitalize()) - created.weekday()) % 7
        if ahead == 0 and clock < created.strftime("%H:%M"):
            ahead = 7
        return created.date() + timedelta(days=ahead)
    try:
        return date.fromisoformat(text)
    except ValueError:
        pass
    match = re.fullmatch(r"([A-Za-z]+)\s+(\d{1,2})(?:,?\s+(\d{4}))?", text)
    if match and match.group(1).capitalize() in MONTHS:
        month, number = MONTHS.index(match.group(1).capitalize()) + 1, int(match.group(2))
        years = [int(match.group(3))] if match.group(3) else range(created.year, created.year + 9)
        for year in years:  # the next one; up to 8 years ahead for February 29
            try:
                found = date(year, month, number)
            except ValueError:
                continue
            if match.group(3) or found >= created.date():
                return found
    return None


def _moment(value) -> datetime | None:
    try:
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except (TypeError, ValueError):
        return None


def scheduled_for(rem: dict) -> datetime | None:
    """The date and time of a one-time reminder."""
    clock = parse_clock(rem.get("time"))
    if not clock:
        return None
    when = None
    if rem.get("date"):
        try:
            when = date.fromisoformat(rem["date"])
        except ValueError:
            pass
    when = when or resolve_date(rem.get("day"), clock, _moment(rem.get("created_at")) or datetime.now())
    return datetime.combine(when, datetime.strptime(clock, "%H:%M").time()) if when else None


def occurrences(rem: dict, now: datetime) -> tuple:
    """Returns (last one that has arrived, next one to come). Either can be None."""
    rtype = rem.get("type") or "one-time"
    if rtype == "one-time":
        when = scheduled_for(rem)
        last, following = (None, when) if when is None or when > now else (when, None)
    else:
        clock = parse_clock(rem.get("time"))
        if not clock:
            return None, None
        step = timedelta(days=1)
        when = datetime.combine(now.date(), datetime.strptime(clock, "%H:%M").time())
        if rtype == "weekly":
            day = str(rem.get("day") or "").capitalize()
            if day not in WEEKDAYS:
                return None, None
            step = timedelta(days=7)
            when -= timedelta(days=(now.weekday() - WEEKDAYS.index(day)) % 7)
        last, following = (when, when + step) if when <= now else (when - step, when)
        created = _moment(rem.get("created_at"))
        if created and last < created.replace(second=0, microsecond=0):
            last = None
    snoozed = _moment(rem.get("snoozed_until"))
    if snoozed and (last is None or snoozed > last):
        if snoozed > now:
            following, last = min(snoozed, following or snoozed), None
        else:
            last = snoozed
    return last, following


def is_done(rem: dict, now: datetime) -> bool:
    """One-time: ticked off. Daily and weekly: this turn, or the coming one, was ticked off."""
    if rem.get("status") == "completed":
        return True
    done_for = _moment(rem.get("done_for"))
    if not done_for:
        return False
    last, following = occurrences(rem, now)
    if following and (done_for >= following or following.date() == now.date()):
        return done_for >= following
    return bool(last and done_for >= last)


def turn_to_tick(rem: dict, now: datetime) -> datetime | None:
    """Which turn of a daily or weekly reminder the user means when they tick it now."""
    last, following = occurrences({**rem, "snoozed_until": None}, now)
    done_for = _moment(rem.get("done_for"))
    snoozed = _moment(rem.get("snoozed_until"))
    if snoozed and (last is None or snoozed > last) and not (done_for and done_for >= snoozed):
        if following and following.date() == now.date() and (last is None or (done_for and done_for >= last)):
            return max(following, snoozed)  # snoozed before today's turn came: that is the one that is done
        return snoozed
    if last and not (done_for and done_for >= last):
        if is_due(rem, now) or last.date() == now.date():
            return last
    return following


def is_due(rem: dict, now: datetime) -> bool:
    """True when it has arrived and was not ticked off, snoozed or dismissed since."""
    last, _ = occurrences(rem, now)
    if last is None or rem.get("status") == "completed":
        return False
    for field in ("done_for", "dismissed_at"):
        moment = _moment(rem.get(field))
        if moment and moment >= last:
            return False
    return (rem.get("type") or "one-time") == "one-time" or now - last < MISSED_WINDOW


def describe_moment(when: datetime, now: datetime) -> str:
    """'today at 5:00 PM', 'tomorrow at 9:00 AM', 'Friday, January 1 at 9:00 AM'."""
    clock = when.strftime("%I:%M %p").lstrip("0")
    days = (when.date() - now.date()).days
    if days in (-1, 0, 1):
        return f"{('today', 'tomorrow', 'yesterday')[days]} at {clock}"
    year = "" if when.year == now.year else f", {when.year}"
    return f"{when.strftime('%A, %B')} {when.day}{year} at {clock}"


def describe(rem: dict, now: datetime) -> str:
    """When the reminder happens, in words."""
    clock = parse_clock(rem.get("time"))
    if not clock:
        return str(rem.get("time") or "no time")
    spoken = datetime.strptime(clock, "%H:%M").strftime("%I:%M %p").lstrip("0")
    if rem.get("type") == "daily":
        return f"every day at {spoken}"
    if rem.get("type") == "weekly":
        return f"every {rem.get('day')} at {spoken}"
    when = scheduled_for(rem)
    return describe_moment(when, now) if when else spoken


def with_state(rem: dict, now: datetime) -> dict:
    """The saved reminder plus what the page needs to show it. Nothing here is saved."""
    last, following = occurrences(rem, now)
    done = is_done(rem, now)
    rtype = rem.get("type") or "one-time"
    if done:
        state = "done"
    elif last and (rtype == "one-time" or is_due(rem, now)):
        state = "overdue"
    elif following and following.date() == now.date():
        state = "today"
    else:
        state = "upcoming"
    moment = last if state == "overdue" else following
    return {
        **rem,
        "state": state,
        "completed": done,
        "when": describe(rem, now),
        "due_at": moment.isoformat() if moment else None,
    }
