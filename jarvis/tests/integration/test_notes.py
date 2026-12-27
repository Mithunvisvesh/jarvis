"""Search in sample notes. Nothing outside the folder is read, nothing is sent without the switch."""
import json
import os
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import ai_provider, notes
from app.assistant_tools import Toolbox, definitions
from app.router import classify
from server import app

client = TestClient(app)


@pytest.fixture
def folder(tmp_path, monkeypatch):
    root = tmp_path / "notes"
    (root / "college").mkdir(parents=True)
    (root / ".obsidian").mkdir()
    (root / "college" / "os.md").write_text(
        "# Scheduling\nRound robin gives each process a time slice.\n\n# Deadlock\nFour conditions: mutual exclusion, hold and wait...\n", encoding="utf-8")
    (root / "shopping.txt").write_text("milk, bread, café beans", encoding="utf-8")
    (root / ".obsidian" / "hidden.md").write_text("deadlock hidden", encoding="utf-8")
    (root / "keys.env").write_text("deadlock=secret", encoding="utf-8")
    (tmp_path / "private.md").write_text("deadlock private", encoding="utf-8")
    monkeypatch.setenv("JARVIS_NOTES_DIRS", str(root))
    return root


def test_finds_the_passage_with_its_file(folder):
    assert notes.search("what do my notes say about deadlocks?") == [
        {"file": "college/os.md", "heading": "Deadlock", "text": "Four conditions: mutual exclusion, hold and wait..."}]
    assert notes.search("cafe") == [] and notes.search("café")[0]["file"] == "shopping.txt"
    assert notes.search("search my notes") == [] and notes.search("") == []


def test_an_edited_note_is_read_again(folder):
    notes.search("milk")
    (folder / "shopping.txt").write_text("only cheese now, nothing else", encoding="utf-8")
    assert notes.search("cheese") and not notes.search("milk")


def test_links_out_of_the_folder_are_not_followed(folder, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.md").write_text("deadlock outside", encoding="utf-8")
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", str(folder / "link"), str(outside)], check=True, capture_output=True)
    else:
        (folder / "link").symlink_to(outside)
    assert (folder / "link" / "secret.md").exists()
    assert [n["file"] for n in notes.search("deadlock", limit=10)] == ["college/os.md"]


@pytest.mark.parametrize("value", ["", ";;", "relative/folder", os.path.abspath(os.sep), "/does/not/exist"])
def test_folders_that_are_not_accepted(monkeypatch, value):
    monkeypatch.setenv("JARVIS_NOTES_DIRS", value)
    assert notes.folders() == [] and notes.search("deadlock") == []


def test_big_and_odd_files_do_not_break_it(folder):
    (folder / "big.md").write_text("deadlock " * 200_000, encoding="utf-8")
    (folder / "binary.txt").write_bytes(bytes(range(256)) * 10)
    assert notes.search("deadlock")[0]["file"] == "college/os.md"


def test_chat_says_how_to_turn_it_on():
    answer = client.post("/api/chat", json={"prompt": "Search my notes for deadlock"}).json()
    assert answer["route"] == "NOTES" and "JARVIS_NOTES_DIRS" in answer["message"]


@pytest.fixture
def sent(monkeypatch):
    """Everything that would have gone to the AI provider."""
    monkeypatch.setenv("GROQ_API_KEY", "x")
    ai_provider.forget_pauses()
    bodies = []

    def call(model, body, timeout):
        bodies.append(json.dumps(body, ensure_ascii=False))
        return ai_provider.Reply("An answer.", [], model.label, 10)

    monkeypatch.setattr(ai_provider, "_call", call)
    return bodies


def test_nothing_is_sent_while_the_switch_is_off(folder, sent):
    question = "What do my notes say about deadlock?"
    answer = client.post("/api/chat", json={"prompt": question}).json()
    assert "mutual exclusion" in answer["message"] and answer["local_only"] is True
    assert sent == []
    # The follow-up: the page marks both messages, and the server drops marked ones
    client.post("/api/chat", json={"prompt": "Explain that more simply", "recent_messages": [
        {"role": "user", "text": question, "local_only": True},
        {"role": "assistant", "text": answer["message"], "local_only": True}]})
    assert len(sent) == 1
    assert "mutual exclusion" not in sent[0] and "search_notes" not in sent[0]
    assert "error" in Toolbox("m").run("search_notes", '{"query": "deadlock"}')


def test_with_the_switch_on_the_model_may_search(folder, sent, monkeypatch):
    monkeypatch.setenv("JARVIS_NOTES_TO_CLOUD", "true")
    assert "search_notes" in [d["function"]["name"] for d in definitions()]
    assert client.post("/api/chat", json={"prompt": "What do my notes say about deadlock?"}).json()["message"] == "An answer."
    assert "mutual exclusion" in Toolbox("m").run("search_notes", '{"query": "deadlock"}')


def test_the_briefing_stays_local(sent):
    answer = client.post("/api/chat", json={"prompt": "Brief me"}).json()
    assert answer["route"] == "BRIEFING" and answer["local_only"] is True and sent == []
    assert client.get("/api/briefing").json()["is_empty"] is True


@pytest.mark.parametrize("prompt, route", [
    ("brief me", "BRIEFING"), ("give me my daily briefing", "BRIEFING"), ("What's on my plan for today?", "BRIEFING"),
    ("what's on today?", "BRIEFING"), ("What is a briefing document?", "CHAT"),
    ("search my notes for recursion", "NOTES"), ("What did I write about TCP in my notes?", "NOTES"),
    ("Remind me to search my notes at 5 PM", "REMINDER"), ("Note that my locker is 12", "MEMORY_STORE"),
])
def test_routes(prompt, route):
    assert classify(prompt) == route
