"""Opens apps, files, folders and websites that the user put on a list. Nothing else.

The list is JARVIS_OPEN_LIST and is empty until the user fills it. Asking for an item only
shows a card; it opens after the click, every time (see confirmations).
"""
import logging
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

_OPEN = re.compile(r"^(?:open|launch|start)\s+(?:up\s+)?(?:my\s+|the\s+)?(.+?)[\s.!?]*$", re.I)


def _is_website(target: str) -> bool:
    try:
        parts = urlsplit(target)
        return parts.scheme in ("http", "https") and bool(parts.hostname) and not parts.username
    except ValueError:
        return False


def _is_usable(target: str) -> bool:
    return _is_website(target) or (Path(target).is_absolute() and Path(target).exists())


def approved() -> dict:
    """The user's list: name -> full path or web address. Unusable entries are left out."""
    items = {}
    for entry in (os.environ.get("JARVIS_OPEN_LIST") or "").split(";"):
        name, _, target = entry.partition("=")
        name, target = " ".join(name.lower().split()), target.strip().strip('"')
        if not name and not target:
            continue
        if name and _is_usable(target):
            items[name] = target
        else:
            logger.warning("An entry in JARVIS_OPEN_LIST was ignored: write name=full path or name=https address.")
    return items


def requested_name(prompt: str) -> str | None:
    """'Open my notes folder' -> 'notes folder'. None when it isn't a request to open something."""
    match = _OPEN.match(prompt)
    return " ".join(match[1].lower().split()) if match else None


def open_item(target: str):
    """Opens the target with the program the computer uses for it. No shell and no arguments."""
    if target not in approved().values():
        raise ValueError("Not on the approved list.")
    if _is_website(target):
        if not webbrowser.open(target):
            raise OSError("No browser could be started.")
    elif sys.platform == "win32":
        os.startfile(target)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target])
