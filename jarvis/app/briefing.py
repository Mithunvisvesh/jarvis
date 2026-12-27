"""The daily briefing. Built from the saved data on this computer; it uses no AI."""
from datetime import datetime, timedelta

from app.memory_store import load_memory, load_missions
from app.reminder_store import list_reminders

MAX_LINES = 6
RECENT_DAYS = 3


def _section(title: str, lines: list) -> str:
    more = [f"- and {len(lines) - MAX_LINES} more"] if len(lines) > MAX_LINES else []
    return "\n".join([title, *lines[:MAX_LINES], *more])


def build_briefing(now: datetime = None) -> dict:
    """Returns {"message", "is_empty"}."""
    now = now or datetime.now()
    reminders = sorted(list_reminders(now), key=lambda r: r["due_at"] or "9")
    sections = []

    overdue = [f"- {r.get('title')} ({r['when']})" for r in reminders if r["state"] == "overdue"]
    if overdue:
        sections.append(_section("Overdue:", overdue))
    today = [f"- {datetime.fromisoformat(r['due_at']).strftime('%I:%M %p').lstrip('0')}: {r.get('title')}"
             for r in reminders if r["state"] == "today" and r["due_at"]]
    if today:
        sections.append(_section("Today:", today))

    steps = []
    for mission in load_missions():
        left = [t for t in mission["tasks"] if not t.get("completed")]
        if left and str(mission.get("status", "active")).lower() == "active":
            steps.append(f"- {mission['title'].removeprefix('Mission: ')}: {left[0].get('text')} ({len(left)} left)")
    if steps:
        sections.append(_section("Next step in each mission:", steps))

    since = (now - timedelta(days=RECENT_DAYS)).isoformat()
    recent = [f"- {f['fact']}" for f in reversed(load_memory()["facts"]) if str(f.get("created_at", "")) >= since]
    if recent:
        sections.append(_section("You recently asked me to remember:", recent))

    greeting = "Good morning" if now.hour < 12 else "Good afternoon" if now.hour < 17 else "Good evening"
    opening = f"{greeting}, Mithun. It's {now.strftime('%A')}, {now.day} {now.strftime('%B')}."
    return {
        "message": "\n\n".join([opening, *(sections or ["Nothing is due today, and no mission has open tasks."])]),
        "is_empty": not sections,
    }
