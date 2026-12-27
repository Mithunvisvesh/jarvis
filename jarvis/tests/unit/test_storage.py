"""Nothing Jarvis does may lose saved data without leaving a copy that can be restored."""
import glob
import json
import os

import pytest

from app import storage
from app.demo_data import load_demo_data
from app.memory_store import (
    FACTS_FILE,
    MISSIONS_FILE,
    add_fact,
    add_mission,
    load_memory,
    load_missions,
)
from app.reminder_store import REMINDERS_FILE, add_reminder, load_reminders
from app.storage import BACKUP_DIR, StorageError, backup_stores, read_json, write_json


def _write_raw(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def _damaged_copies(path):
    return glob.glob(os.path.splitext(path)[0] + ".damaged-*")


@pytest.mark.parametrize("path, load, save_something", [
    (FACTS_FILE, lambda: load_memory()["facts"], lambda: add_fact("I like tea")),
    (MISSIONS_FILE, load_missions, lambda: add_mission("Mission: X", "x", ["a"])),
    (REMINDERS_FILE, load_reminders, lambda: add_reminder("walk", "daily", "08:00")),
])
@pytest.mark.parametrize("damage", ['{"facts": [{"id": "1", "fa', "", '"just text"', '[1, 2]'])
def test_damaged_file_is_kept_when_something_is_saved(path, load, save_something, damage):
    _write_raw(path, damage)
    assert load() == []
    save_something()
    assert len(load()) == 1
    copies = _damaged_copies(path)
    assert len(copies) == 1
    with open(copies[0], encoding="utf-8") as f:
        assert f.read() == damage


def test_unreadable_file_is_never_treated_as_empty(monkeypatch):
    add_fact("I like tea")
    real_open = open

    def refuse(path, mode="r", *args, **kwargs):
        if path == FACTS_FILE and "r" in mode:
            raise PermissionError("in use")
        return real_open(path, mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", refuse)
    with pytest.raises(StorageError):
        add_fact("I like coffee")
    monkeypatch.undo()
    assert [f["fact"] for f in load_memory()["facts"]] == ["I like tea"]


def test_failed_write_leaves_the_old_file(monkeypatch):
    write_json(FACTS_FILE, {"facts": []})

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(storage.os, "fsync", fail)
    with pytest.raises(StorageError):
        write_json(FACTS_FILE, {"facts": [{"id": "1", "fact": "new"}]})
    monkeypatch.undo()
    assert read_json(FACTS_FILE, None) == {"facts": []}
    assert os.listdir(os.path.dirname(FACTS_FILE)) == ["facts.json"]


def test_backup_holds_the_current_data_and_is_skipped_when_there_is_none():
    assert backup_stores("test") is None
    add_fact("I like tea")
    folder = backup_stores("test")
    with open(os.path.join(folder, "facts.json"), encoding="utf-8") as f:
        assert json.load(f)["facts"][0]["fact"] == "I like tea"


def test_demo_load_backs_up_first():
    add_fact("I like tea")
    assert load_demo_data()["backup"] is True
    assert "I like tea" not in json.dumps(load_memory())
    folders = os.listdir(BACKUP_DIR)
    assert len(folders) == 1
    with open(os.path.join(BACKUP_DIR, folders[0], "facts.json"), encoding="utf-8") as f:
        assert "I like tea" in f.read()


def test_nothing_is_replaced_when_the_backup_fails(monkeypatch):
    add_fact("I like tea")

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(storage.shutil, "copy2", fail)
    with pytest.raises(StorageError):
        load_demo_data()
    assert load_memory()["facts"][0]["fact"] == "I like tea"
