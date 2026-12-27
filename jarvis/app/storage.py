"""Safe reading and writing of the JSON stores in the data folder."""
import json
import logging
import os
import shutil
import time
from datetime import datetime

from app.config import DATA_DIR

logger = logging.getLogger(__name__)

STORE_NAMES = ("facts.json", "missions.json", "reminders.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")


class StorageError(RuntimeError):
    """The store could not be read or written safely, so nothing was changed."""


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def _replace(source: str, target: str):
    """os.replace, with a few retries because Windows refuses while another process reads."""
    for attempt in range(10):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.05)


def set_aside(path: str) -> str:
    """Moves a damaged file out of the way so that no later save can overwrite it."""
    root, ext = os.path.splitext(path)
    target = f"{root}.damaged-{_stamp()}{ext}"
    try:
        _replace(path, target)
    except OSError as e:
        raise StorageError(f"{os.path.basename(path)} is damaged and could not be set aside: {e}") from e
    logger.error(f"{os.path.basename(path)} was damaged. The original is kept as {os.path.basename(target)}.")
    return target


def read_json(path: str, default, valid=None):
    """Returns the file's content, or `default` when it is missing or damaged.

    A damaged file is kept under another name. A file that exists but can't be opened
    raises StorageError: treating it as empty would let the next save erase it.
    """
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return default
    except ValueError:  # not JSON, or not UTF-8
        set_aside(path)
        return default
    except OSError as e:
        raise StorageError(f"Could not read {os.path.basename(path)}: {e}") from e
    if valid is not None and not valid(data):
        set_aside(path)
        return default
    return data


def write_json(path: str, data):
    """Writes to a temporary file first, so a failed write leaves the old file intact."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = f"{path}.{os.getpid()}-{time.monotonic_ns()}.tmp"
    try:
        with open(temporary, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        _replace(temporary, path)
    except (OSError, TypeError, ValueError) as e:
        raise StorageError(f"Could not save {os.path.basename(path)}: {e}") from e
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def backup_stores(reason: str) -> str | None:
    """Copies every store that exists to data/backups. Returns the folder, or None if there was nothing."""
    existing = [n for n in STORE_NAMES if os.path.exists(os.path.join(DATA_DIR, n))]
    if not existing:
        return None
    folder = os.path.join(BACKUP_DIR, f"{_stamp()}-{reason}")
    try:
        os.makedirs(folder)
        for name in existing:
            shutil.copy2(os.path.join(DATA_DIR, name), os.path.join(folder, name))
    except OSError as e:
        raise StorageError(f"Could not make a backup, so nothing was changed: {e}") from e
    return folder
