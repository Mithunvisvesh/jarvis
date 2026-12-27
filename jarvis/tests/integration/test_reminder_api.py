from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.reminder_parser import when_updates
from app.reminder_store import add_reminder, load_reminders, update_reminder
from server import app

client = TestClient(app)


def test_agenda_form_reads_plain_words():
    rem = client.post("/api/reminders", json={"title": "call home", "when": "every Sunday at 9 AM"}).json()
    assert (rem["title"], rem["type"], rem["day"], rem["time"]) == ("call home", "weekly", "Sunday", "09:00")
    assert rem["when"] == "every Sunday at 9:00 AM"


def test_schedule_inside_the_title_is_used_when_the_box_is_empty():
    rem = client.post("/api/reminders", json={"title": "call home daily at 9 PM", "when": ""}).json()
    assert (rem["title"], rem["type"], rem["time"]) == ("call home", "daily", "21:00")


@pytest.mark.parametrize("body", [
    {"title": "call", "when": "banana"}, {"title": "call", "time": "banana"}, {"title": "call at 25:99"},
    {"title": "", "time": "10:00"}, {"title": "call", "time": "10:00", "type": "yearly"},
])
def test_bad_input_is_refused_with_a_reason(body):
    response = client.post("/api/reminders", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert load_reminders() == []


def test_edit_snooze_dismiss_and_finish():
    rem = client.post("/api/reminders", json={"title": "call", "time": "10:00", "type": "daily"}).json()
    url = f"/api/reminders/{rem['id']}"
    assert client.patch(url, json={"time": "7 PM"}).json()["time"] == "19:00"
    assert client.patch(url, json={"time": "banana"}).status_code == 422
    assert client.post(f"{url}/snooze", json={"minutes": 10}).status_code == 200
    assert client.post(f"{url}/snooze", json={"minutes": 0}).status_code == 422
    assert client.post(f"{url}/dismiss").status_code == 200
    assert client.patch(url, json={"status": "completed"}).json()["completed"] is True
    assert client.patch(url, json={"status": "pending"}).json()["completed"] is False
    assert client.patch(url, json={"status": "gone"}).status_code == 422
    assert client.post("/api/reminders/none/snooze", json={}).status_code == 404


def test_chat_says_when_and_refuses_an_impossible_time():
    ask = lambda prompt: client.post("/api/chat", json={"prompt": prompt}).json()["message"]
    assert "every day at 8:00 PM" in ask("Remind me to walk daily at 8 PM")
    assert "can't read the time" in ask("Remind me to walk at 25:99")
    assert "not a day I understand" in ask("Remind me to walk on February 31 at 5 PM")
    assert len(load_reminders()) == 1
    assert "walk: every day at 8:00 PM" in ask("show my reminders")


def test_edit_in_words():
    rem = client.post("/api/reminders", json={"title": "gym", "when": "every Sunday at 9 AM"}).json()
    url = f"/api/reminders/{rem['id']}"
    changed = client.patch(url, json={"title": "run", "when": ""}).json()
    assert (changed["title"], changed["when"]) == ("run", rem["when"])
    changed = client.patch(url, json={"title": "run", "when": "7 PM"}).json()
    assert (changed["type"], changed["day"], changed["time"]) == ("weekly", rem["day"], "19:00")
    assert client.patch(url, json={"title": "run", "when": "daily at 6 AM"}).json()["type"] == "daily"
    assert client.patch(url, json={"title": "run", "when": "banana"}).status_code == 422


def test_a_day_alone_keeps_the_time():
    rem = client.post("/api/reminders", json={"title": "gym", "when": "every Monday at 8 PM"}).json()
    changed = client.patch(f"/api/reminders/{rem['id']}", json={"when": "on Friday"}).json()
    assert (changed["type"], changed["day"], changed["time"]) == ("weekly", "Friday", "20:00")
    rem = client.post("/api/reminders", json={"title": "call", "when": "tomorrow at 8 PM"}).json()
    changed = client.patch(f"/api/reminders/{rem['id']}", json={"when": "January 3"}).json()
    assert changed["time"] == "20:00" and changed["due_at"][5:] == "01-03T20:00:00"


def test_a_time_alone_moves_an_overdue_reminder_ahead():
    yesterday = datetime.now() - timedelta(days=1)
    rem = add_reminder("call", "one-time", yesterday.strftime("%H:%M"), now=yesterday)
    changed = client.patch(f"/api/reminders/{rem['id']}", json={"when": "11:59 PM"}).json()
    assert changed["state"] == "today"


def test_a_single_day_does_not_end_a_repeating_reminder():
    rem = client.post("/api/reminders", json={"title": "gym", "when": "every Monday at 8 PM"}).json()
    assert client.patch(f"/api/reminders/{rem['id']}", json={"when": "tomorrow"}).status_code == 422
    assert client.patch(f"/api/reminders/{rem['id']}", json={"when": "today at 11:59 PM"}).status_code == 422
    assert load_reminders()[0]["type"] == "weekly"
    assert client.patch(f"/api/reminders/{rem['id']}", json={"when": "Friday at 5 PM"}).json()["when"] == "every Friday at 5:00 PM"


def test_a_time_alone_after_todays_time_is_over_means_tomorrow():
    now = datetime(2026, 12, 27, 15)
    rem = add_reminder("call", "one-time", "09:00", now=datetime(2026, 12, 27, 8))
    changed = update_reminder(rem["id"], when_updates(rem, "10 am", now), now=now)
    assert (changed["date"], changed["time"]) == ("2026-12-28", "10:00")
