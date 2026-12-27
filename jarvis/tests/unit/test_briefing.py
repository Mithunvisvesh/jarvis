from datetime import datetime

from app.briefing import build_briefing
from app.memory_store import add_fact, add_mission, load_memory, save_memory, set_task_done
from app.reminder_store import add_reminder, update_reminder

NOW = datetime(2026, 12, 25, 8, 0)


def test_empty():
    briefing = build_briefing(NOW)
    assert briefing["is_empty"] and "Friday, 25 December" in briefing["message"]
    assert "Nothing is due today" in briefing["message"]


def test_full():
    made = datetime(2026, 12, 23, 9, 0)
    add_reminder("pay rent", "one-time", "10:00", "today", now=made)
    add_reminder("gym", "daily", "18:00", now=made)
    add_reminder("dentist", "one-time", "09:00", "January 3", now=made)
    done = add_reminder("done thing", "one-time", "10:00", "today", now=made)
    update_reminder(done["id"], {"status": "completed"})
    mission = add_mission("Mission: Exam", "exam", ["read", "practise"])
    set_task_done(mission["id"], mission["tasks"][0]["id"], True)
    add_fact("old fact")
    add_fact("The wifi is in the blue notebook")
    memory = load_memory()
    memory["facts"][0]["created_at"] = "2026-12-01T08:00:00"
    memory["facts"][1]["created_at"] = "2026-12-24T08:00:00"
    save_memory(memory)
    assert build_briefing(NOW)["message"] == (
        "Good morning, Mithun. It's Friday, 25 December.\n\n"
        "Overdue:\n- pay rent (Wednesday, December 23 at 10:00 AM)\n- gym (every day at 6:00 PM)\n\n"
        "Next step in each mission:\n- Exam: practise (1 left)\n\n"
        "You recently asked me to remember:\n- The wifi is in the blue notebook")


def test_today_and_long_lists():
    for hour in range(9, 18):
        add_reminder(f"thing {hour}", "one-time", f"{hour:02d}:00", now=NOW)
    message = build_briefing(NOW)["message"]
    assert "Today:\n- 9:00 AM: thing 9\n" in message and message.endswith("- and 3 more")
