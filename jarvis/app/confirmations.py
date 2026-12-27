"""Deletions and things to open that wait for a click. The AI can ask for one, but only the user can start it."""
import threading
import time
import uuid

from app.launcher import open_item
from app.memory_store import delete_fact, delete_mission
from app.reminder_store import delete_reminder

VALID_SECONDS = 600
_DELETE = {"reminder": delete_reminder, "mission": delete_mission, "memory": delete_fact}

_lock = threading.Lock()
_waiting = {}


def ask_to_delete(kind: str, item_id: str, title: str) -> dict:
    """Returns the card to show. Nothing is deleted yet."""
    return _card(kind, item_id, title)


def ask_to_open(name: str, target: str) -> dict:
    """Returns the card to show. Nothing is opened yet."""
    return {**_card("open", target, name), "target": target}


def _card(kind: str, item_id: str, title: str) -> dict:
    card = {"id": str(uuid.uuid4()), "kind": kind, "title": title}
    with _lock:
        for old in [k for k, v in _waiting.items() if v["until"] < time.monotonic()]:
            del _waiting[old]
        _waiting[card["id"]] = {"kind": kind, "item_id": item_id, "until": time.monotonic() + VALID_SECONDS}
    return card


def confirm(card_id: str) -> bool | None:
    """Deletes or opens the item. None: no such card, or too old. False: the item was already gone."""
    with _lock:
        waiting = _waiting.pop(card_id, None)
    if not waiting or waiting["until"] < time.monotonic():
        return None
    if waiting["kind"] == "open":
        open_item(waiting["item_id"])
        return True
    return _DELETE[waiting["kind"]](waiting["item_id"])


def cancel(card_id: str):
    with _lock:
        _waiting.pop(card_id, None)
