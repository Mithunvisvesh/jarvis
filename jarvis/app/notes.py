"""Read-only search in the user's own notes.

Off until JARVIS_NOTES_DIRS names one or more folders (separated by ;). Matching passages
stay on this computer unless JARVIS_NOTES_TO_CLOUD is "true".
"""
import logging
import os
import re
from pathlib import Path

from app.memory_store import FILLER, word_stems

logger = logging.getLogger(__name__)

FILE_TYPES = (".md", ".txt")
MAX_FILE_BYTES = 1_000_000
MAX_FILES = 3000
PASSAGE_CHARACTERS = 500

_ABOUT_NOTES = FILLER | {"note", "search", "find", "look", "anything", "file", "wrote", "written", "write", "read"}
_cache = {}  # path -> (modified, size, passages)


def folders() -> list:
    """The chosen folders that exist. A whole drive is never accepted."""
    found = []
    for name in (os.environ.get("JARVIS_NOTES_DIRS") or "").split(";"):
        name = name.strip().strip('"')
        if not name:
            continue
        folder = Path(name).expanduser()
        if not folder.is_absolute() or not folder.is_dir() or folder.resolve().parent == folder.resolve():
            logger.warning("A folder in JARVIS_NOTES_DIRS was ignored: it must be the full path of an existing folder, not a whole drive.")
            continue
        found.append(folder.resolve())
    return found


def may_go_to_cloud() -> bool:
    return (os.environ.get("JARVIS_NOTES_TO_CLOUD") or "").strip().lower() == "true"


def _files(root: Path):
    """The note files in a folder. Hidden folders and links that lead out of it are skipped."""
    for here, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "node_modules"
                         and (Path(here) / d).resolve().is_relative_to(root))
        for name in sorted(names):
            path = Path(here) / name
            if name.startswith(".") or path.suffix.lower() not in FILE_TYPES:
                continue
            real = path.resolve()
            if real.is_relative_to(root) and real.suffix.lower() in FILE_TYPES:
                yield real


def _passages(path: Path) -> list:
    """Paragraphs with the heading they stand under."""
    stat = path.stat()
    if stat.st_size > MAX_FILE_BYTES:
        return []
    cached = _cache.get(path)
    if cached and cached[:2] == (stat.st_mtime_ns, stat.st_size):
        return cached[2]
    passages, heading = [], ""
    for block in re.split(r"\n\s*\n|\n(?=#{1,6} )", path.read_text(encoding="utf-8-sig", errors="replace")):
        block = block.strip()
        first, _, rest = block.partition("\n")
        if re.match(r"#{1,6} ", first):
            heading, block = first.lstrip("# ").strip(), rest.strip()
        for start in range(0, len(block), PASSAGE_CHARACTERS):
            text = block[start:start + PASSAGE_CHARACTERS].strip()
            passages.append((heading, text, word_stems(f"{path.stem} {heading} {text}")))
    _cache[path] = (stat.st_mtime_ns, stat.st_size, passages)
    return passages


def search(query: str, limit: int = 3) -> list:
    """Returns [{"file", "heading", "text"}], best match first."""
    wanted = word_stems(query) - _ABOUT_NOTES
    found, count = [], 0
    for root in folders() if wanted else []:
        for path in _files(root):
            count += 1
            if count > MAX_FILES:
                logger.warning(f"Only the first {MAX_FILES} note files were searched.")
                break
            try:
                passages = _passages(path)
            except OSError:
                continue
            for heading, text, words in passages:
                hits = len(wanted & words)
                if hits and text:
                    found.append((hits, -len(words), str(path.relative_to(root)).replace("\\", "/"), heading, text))
        if count > MAX_FILES:
            break
    found.sort(key=lambda f: (-f[0], -f[1], f[2]))
    best = found[0][0] if found else 0
    return [{"file": file, "heading": heading, "text": text}
            for hits, _, file, heading, text in found[:limit] if hits * 2 >= best]


def status() -> dict:
    """For the Settings page."""
    return {"folders": [str(f) for f in folders()], "to_cloud": may_go_to_cloud()}
