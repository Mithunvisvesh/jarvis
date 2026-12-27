from datetime import datetime

from fastapi.testclient import TestClient
from server import app
from app.memory_store import add_fact
from app.reminder_store import add_reminder

client = TestClient(app)

def test_get_and_delete_memory_endpoints():
    # 1. Verify initially empty
    response = client.get("/api/memory")
    assert response.status_code == 200
    data = response.json()
    assert len(data["facts"]) == 0

    # 2. Add a fact
    fact = add_fact("Google DeepMind created Antigravity")
    
    # 3. Verify get retrieves it
    response = client.get("/api/memory")
    assert response.status_code == 200
    data = response.json()
    assert len(data["facts"]) == 1
    assert data["facts"][0]["fact"] == "Google DeepMind created Antigravity"
    assert data["facts"][0]["id"] == fact["id"]

    # 4. Delete the fact
    response = client.delete(f"/api/memory/{fact['id']}")
    assert response.status_code == 200
    assert response.json()["status"] == "success"

    # 5. Verify deleted fact is gone
    response = client.get("/api/memory")
    assert response.status_code == 200
    assert len(response.json()["facts"]) == 0

    # 6. Delete non-existent fact returns HTTP 404
    response = client.delete("/api/memory/non-existent-id")
    assert response.status_code == 404


def test_get_due_reminders_endpoint():
    # 1. Add a reminder
    rem = add_reminder(
        title="submit capstone",
        rtype="one-time",
        time="09:00",
        day="July 6",
        now=datetime(2026, 7, 1)
    )

    # 2. Query due reminders with a matching date
    response = client.get("/api/reminders/due?current_dt=2026-07-06T09:00:00")
    assert response.status_code == 200
    due = response.json()
    assert len(due) == 1
    assert due[0]["id"] == rem["id"]
    assert due[0]["title"] == "submit capstone"

    # 3. Query due reminders before that time
    response = client.get("/api/reminders/due?current_dt=2026-07-06T08:59:00")
    assert response.status_code == 200
    assert len(response.json()) == 0


def test_export_diagnostics_endpoint():
    # 1. Add some data
    add_fact("Antigravity is amazing")
    add_reminder("submit report", "daily", "08:30")

    # 2. Export JSON
    response = client.get("/api/diagnostics/export?format=json")
    assert response.status_code == 200
    assert "application/json" in response.headers["content-type"]
    assert "attachment; filename=jarvis_diagnostics.json" in response.headers["content-disposition"]
    data = response.json()
    assert data["system_status"] == "ONLINE"
    assert len(data["memories"]) == 1
    assert len(data["reminders"]) == 1

    # 3. Export HTML/PDF
    response = client.get("/api/diagnostics/export?format=html")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "JARVIS CORE DIAGNOSTICS REPORT" in response.text
