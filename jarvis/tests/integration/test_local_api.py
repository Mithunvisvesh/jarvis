"""Only Jarvis's own pages may use the API, and a wipe always leaves a backup."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from app.memory_store import add_fact, add_mission, load_memory, load_missions
from app.reminder_store import add_reminder, load_reminders
from app.storage import BACKUP_DIR
from app.trace_store import load_traces, save_traces
from server import app

client = TestClient(app)
OWN_PAGE = "http://localhost:4173"


def _fill():
    add_fact("I like tea")
    add_mission("Mission: X", "x", ["a"])
    add_reminder("walk", "daily", "08:00")
    save_traces([{"workflow_id": "wf-1", "prompt": "private question"}])


@pytest.mark.parametrize("headers", [
    {"origin": "https://evil.example"},
    {"origin": "http://localhost:9999"},
    {"origin": "null"},
    {"sec-fetch-site": "cross-site"},
    {"host": "evil.example"},
    {"host": "evil.example:8001"},
    {"host": "localhost.evil.example"},
    {"host": ""},
])
@pytest.mark.parametrize("method, path", [
    ("POST", "/api/demo/load"), ("DELETE", "/api/db/clear"), ("DELETE", "/api/db/memory"),
    ("GET", "/api/memory"), ("GET", "/api/diagnostics/export"),
])
def test_other_sites_are_refused(headers, method, path):
    _fill()
    response = client.request(method, path, headers=headers)
    assert response.status_code == 403
    assert "I like tea" not in response.text
    assert load_memory()["facts"][0]["fact"] == "I like tea"


def test_preflight_from_another_site_is_refused():
    response = client.options("/api/db/clear", headers={
        "origin": "https://evil.example", "access-control-request-method": "DELETE"})
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("host", ["localhost:8001", "127.0.0.1:8001", "[::1]:8001"])
def test_own_page_is_accepted(host):
    headers = {"origin": OWN_PAGE, "host": host}
    response = client.get("/api/memory", headers=headers)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == OWN_PAGE
    preflight = client.options("/api/db/clear", headers={**headers, "access-control-request-method": "DELETE"})
    assert preflight.status_code == 200


def test_full_wipe_clears_everything_and_keeps_a_backup():
    _fill()
    response = client.delete("/api/db/clear")
    assert response.status_code == 200
    assert response.json()["backup"] is True
    assert load_memory()["facts"] == [] and load_missions() == [] and load_reminders() == []
    assert load_traces() == []
    folder = os.path.join(BACKUP_DIR, os.listdir(BACKUP_DIR)[0])
    assert sorted(os.listdir(folder)) == ["facts.json", "missions.json", "reminders.json"]
    with open(os.path.join(folder, "facts.json"), encoding="utf-8") as f:
        assert json.load(f)["facts"][0]["fact"] == "I like tea"


def test_wipe_stops_when_the_backup_fails(monkeypatch):
    _fill()

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr("app.storage.shutil.copy2", fail)
    response = client.delete("/api/db/clear")
    assert response.status_code == 503
    assert "nothing was changed" in response.json()["detail"]
    assert len(load_memory()["facts"]) == 1 and len(load_traces()) == 1
