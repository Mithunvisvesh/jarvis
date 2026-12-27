"""Opening things from the approved list, with a fake launcher. Nothing is really opened."""
import json
import os

import pytest
from fastapi.testclient import TestClient

from app import launcher
from app.assistant import needs_ai
from app.assistant_tools import Toolbox, definitions
from app.router import classify
from server import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def opened(monkeypatch):
    """Everything that would have been opened."""
    calls = []
    monkeypatch.setattr(launcher.webbrowser, "open", lambda url: calls.append(url) or True)
    monkeypatch.setattr(os, "startfile", calls.append, raising=False)
    monkeypatch.setattr(launcher.subprocess, "Popen", lambda args: calls.append(args[-1]))
    return calls


@pytest.fixture
def listed(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_OPEN_LIST", f"Notes Folder={tmp_path}; github = https://github.com")
    return str(tmp_path)


def ask(prompt):
    return client.post("/api/chat", json={"prompt": prompt}).json()


def test_the_list_is_empty_by_default(opened):
    assert launcher.approved() == {}
    answer = ask("Open github")
    assert answer["confirm"] is None and "JARVIS_OPEN_LIST" in answer["message"] and opened == []


def test_opens_only_after_the_click_and_once_per_click(listed, opened):
    card = ask("Hey Jarvis, please open my notes folder")["confirm"]
    assert (card["kind"], card["title"], card["target"]) == ("open", "notes folder", listed)
    assert opened == []
    assert client.post(f"/api/confirm/{card['id']}").status_code == 200
    assert opened == [listed]
    assert client.post(f"/api/confirm/{card['id']}").status_code == 404
    assert opened == [listed]


def test_cancel(listed, opened):
    card = ask("open github")["confirm"]
    client.delete(f"/api/confirm/{card['id']}")
    assert client.post(f"/api/confirm/{card['id']}").status_code == 404 and opened == []


def test_an_item_taken_off_the_list_no_longer_opens(listed, opened, monkeypatch):
    card = ask("open github")["confirm"]
    monkeypatch.setenv("JARVIS_OPEN_LIST", "")
    assert client.post(f"/api/confirm/{card['id']}").status_code == 502 and opened == []


@pytest.mark.parametrize("prompt", ["open calc", "launch https://evil.example", "open C:\\Windows\\System32\\cmd.exe", "open github; calc"])
def test_anything_else_is_refused(listed, opened, prompt):
    answer = ask(prompt)
    assert answer["confirm"] is None and opened == []


@pytest.mark.parametrize("entry", [
    "x=calc.exe", "x=javascript:alert(1)", "x=file:///C:/Windows", "x=ms-settings:", "x=https://", "x=https://user:pw@site.example",
    "x=/does/not/exist", "=https://github.com", "x="])
def test_unusable_entries_are_ignored(monkeypatch, entry):
    monkeypatch.setenv("JARVIS_OPEN_LIST", entry)
    assert launcher.approved() == {}


def test_the_model_can_only_show_a_card(listed, opened):
    box = Toolbox("m")
    assert "Only these" in box.run("ask_to_open", '{"name": "calc"}')
    assert json.loads(box.run("ask_to_open", '{"name": "GitHub"}'))["opened"] is False
    assert box.card["target"] == "https://github.com" and opened == []
    assert "Only one card" in box.run("ask_to_open", '{"name": "notes folder"}')
    tool = [d["function"] for d in definitions() if d["function"]["name"] == "ask_to_open"][0]
    assert tool["parameters"]["properties"]["name"]["enum"] == ["notes folder", "github"]


def test_the_tool_is_hidden_while_the_list_is_empty():
    assert "ask_to_open" not in [d["function"]["name"] for d in definitions()]


def test_routes(listed):
    assert classify("start github") == "OPEN" and not needs_ai("OPEN", "open github")
    assert classify("start a mission to learn Rust") == "MISSION"
    assert classify("Open questions are hard, how do I answer them well?") == "CHAT"
    assert needs_ai("OPEN", "open the pod bay doors")
