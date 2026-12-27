"""Turns a goal into a saved mission with tasks."""
import json
import re

from app import ai_provider
from app.memory_store import add_mission, derive_mission_title, load_missions


def starter_tasks(goal: str) -> list:
    """A plain checklist for when no AI is available."""
    subject = derive_mission_title(goal).removeprefix("Mission: ").rstrip(".")
    return [
        f"Write down what \"done\" means for {subject}",
        "List what is left to do",
        "Pick the smallest useful part and finish it",
        "Work through the remaining parts",
        "Check the result against what \"done\" means",
    ]


def plan_tasks(goal: str) -> tuple:
    """Returns (tasks, True) from the AI, or (starter tasks, False) without it."""
    try:
        reply = ai_provider.chat([
            {"role": "system", "content": "Break the user's goal into 5 to 7 specific, actionable tasks, in order. Answer only with a JSON array of short strings."},
            {"role": "user", "content": goal[:2000]},
        ])
        found = re.search(r"\[.*\]", reply.text, re.S)
        tasks = json.loads(found.group()) if found else []
        tasks = [t.strip()[:200] for t in tasks if isinstance(t, str) and t.strip()]
        if tasks:
            return tasks[:10], True
    except (ai_provider.AIUnavailable, ValueError):
        pass
    return starter_tasks(goal), False


def create_mission(goal: str) -> dict:
    """Saves a mission for the goal. The extra keys describe what happened; they are not saved."""
    title = derive_mission_title(goal)
    existing = find_mission(title)
    if existing:
        return {**existing, "already_exists": True, "planned_by_ai": False}
    tasks, planned_by_ai = plan_tasks(goal)
    return {**add_mission(title, goal, tasks), "already_exists": False, "planned_by_ai": planned_by_ai}


def find_mission(title: str) -> dict | None:
    return next((m for m in load_missions() if m["title"].lower() == title.lower()), None)
