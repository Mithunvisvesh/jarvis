"""The only place that talks to an AI model.

Only the free models listed here can be used. There is no setting that selects any other
model, and when the free limits are used up Jarvis says so and carries on without AI.
"""
import logging
import os
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import httpx

logger = logging.getLogger(__name__)
# httpx logs full addresses, and Cloudflare's contains the account ID
logging.getLogger("httpx").setLevel(logging.WARNING)

CALL_TIMEOUT = 30.0
STILL_WORKS = "Reminders, missions, memory and system stats still work."


@dataclass(frozen=True)
class Model:
    provider: str
    name: str
    label: str
    url: str
    key: str | None = None  # the setting that holds the key
    on_this_computer: bool = False
    extra: dict = field(default_factory=dict)

    @property
    def id(self) -> str:
        return f"{self.provider}:{self.name}"


ALLOWED = {m.id: m for m in (
    Model("cloudflare", "@cf/openai/gpt-oss-120b", "gpt-oss-120b on Cloudflare",
          "https://api.cloudflare.com/client/v4/accounts/{CLOUDFLARE_ACCOUNT_ID}/ai/v1/chat/completions",
          key="CLOUDFLARE_API_TOKEN"),
    Model("groq", "openai/gpt-oss-120b", "gpt-oss-120b on Groq",
          "https://api.groq.com/openai/v1/chat/completions",
          key="GROQ_API_KEY", extra={"reasoning_effort": "low"}),
    Model("ollama", "qwen2.5:3b", "qwen2.5:3b on this computer",
          "http://127.0.0.1:11434/v1/chat/completions", on_this_computer=True),
)}
DEFAULT_MODELS = "cloudflare:@cf/openai/gpt-oss-120b,groq:openai/gpt-oss-120b"


@dataclass
class Reply:
    text: str
    tool_calls: list
    model: str
    tokens: int


class AIUnavailable(Exception):
    """No model answered. The message says why, in words for the user."""


class _CallFailed(Exception):
    def __init__(self, kind: str, wait: float):
        super().__init__(kind)
        self.kind, self.wait = kind, wait


_lock = threading.Lock()
_paused = {}  # model ID -> (kind, time.time() when it may be used again)


def _setting(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def chosen_models() -> list:
    """The models from JARVIS_AI_MODELS, in order. Anything that is not on the list is dropped."""
    wanted = [w.strip() for w in (_setting("JARVIS_AI_MODELS") or DEFAULT_MODELS).split(",") if w.strip()]
    unknown = [w for w in wanted if w not in ALLOWED and w.lower() != "off"]
    if unknown:
        logger.warning(f"JARVIS_AI_MODELS: {len(unknown)} model(s) ignored, because only these free ones are allowed: {', '.join(ALLOWED)}")
    return [ALLOWED[w] for w in dict.fromkeys(wanted) if w in ALLOWED]


def _address(model: Model) -> str | None:
    """The address to call, or None when a setting for this model is missing or malformed."""
    if model.key and not _setting(model.key):
        return None
    if "{CLOUDFLARE_ACCOUNT_ID}" in model.url:
        account = _setting("CLOUDFLARE_ACCOUNT_ID")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            return None
        return model.url.replace("{CLOUDFLARE_ACCOUNT_ID}", account)
    return model.url


def _pause_of(model: Model) -> tuple | None:
    with _lock:
        pause = _paused.get(model.id)
        if pause and pause[1] <= time.time():
            del _paused[model.id]
            return None
        return pause


def _ready() -> list:
    return [m for m in chosen_models() if _address(m) and not _pause_of(m)]


def is_available() -> bool:
    return bool(_ready())


def problem() -> str | None:
    """Why there is no AI right now, in words for the user. None when there is."""
    if is_available():
        return None
    models = [m for m in chosen_models() if _address(m)]
    if not models:
        return f"No AI model is set up, so I can only follow simple requests. {STILL_WORKS}"
    pauses = [p for p in (_pause_of(m) for m in models) if p]
    if not pauses:  # one has just come back
        return None
    kind, until = min(pauses, key=lambda p: p[1])
    kinds = {p[0] for p in pauses}
    if kinds <= {"daily", "minute"}:
        when = datetime.fromtimestamp(until)
        if kind == "minute":
            return f"The free AI models need a short break. Try again in about {max(1, round((until - time.time()) / 60))} min. {STILL_WORKS}"
        clock = when.strftime("%I:%M %p").lstrip("0").lower()
        return f"Free AI limit reached. It resets at {clock}. {STILL_WORKS}"
    if "key" in kinds and kinds <= {"key", "daily", "minute"}:
        names = " and ".join(m.key for m in models if (_pause_of(m) or ("",))[0] == "key")
        return f"The AI provider refused the key. Check {names} in jarvis/.env. {STILL_WORKS}"
    return f"I can't reach the AI model right now. {STILL_WORKS}"


def status() -> dict:
    """For the Settings page. Never contains a key."""
    ready = _ready()
    return {
        "active": ready[0].label if ready else None,
        "problem": problem(),
        "models": [{
            "label": m.label,
            "on_this_computer": m.on_this_computer,
            "state": "not set up" if not _address(m) else
                     {"daily": "limit reached", "minute": "short break", "key": "key refused"}.get(pause[0], "not reachable")
                     if (pause := _pause_of(m)) else "ready",
        } for m in chosen_models()],
    }


def _seconds_to_reset() -> float:
    """Free daily limits start again at 00:00 UTC, 5:30 am in India."""
    now = datetime.now(timezone.utc)
    midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return (midnight - now).total_seconds()


def _failure(model: Model, response: httpx.Response) -> _CallFailed:
    text = response.text.lower()
    try:
        retry_after = float(response.headers.get("retry-after", ""))
    except ValueError:
        retry_after = None
    code = response.status_code
    if code == 402:
        return _CallFailed("daily", _seconds_to_reset())
    if code == 429:
        if model.provider == "cloudflare" and ("neurons" in text or "4006" in text or "daily" in text):
            return _CallFailed("daily", _seconds_to_reset())
        if "per day" in text:
            return _CallFailed("daily", retry_after or _seconds_to_reset())
        return _CallFailed("minute", min(retry_after or 60, 3600))
    if code in (401, 403):
        return _CallFailed("key", 600)
    if code >= 500:
        return _CallFailed("down", 60)
    return _CallFailed("request", 0)  # this request was refused; the next one may be fine


def _client(timeout: float) -> httpx.Client:
    return httpx.Client(timeout=timeout, follow_redirects=False)


def _call(model: Model, body: dict, timeout: float) -> Reply:
    headers = {"Authorization": f"Bearer {_setting(model.key)}"} if model.key else {}
    try:
        with _client(timeout) as client:
            response = client.post(_address(model), json={"model": model.name, **body, **model.extra}, headers=headers)
    except (httpx.HTTPError, httpx.InvalidURL, UnicodeError):
        raise _CallFailed("down", 60) from None  # the original error can contain the address
    if response.status_code != 200:
        raise _failure(model, response)
    try:
        data = response.json()
        message = data["choices"][0]["message"]
        text = message.get("content") or ""
        calls = [{
            "id": str(c.get("id") or f"call_{i}"),
            "type": "function",
            "function": {"name": str(c["function"]["name"]), "arguments": c["function"].get("arguments") or "{}"},
        } for i, c in enumerate(message.get("tool_calls") or [])]
        tokens = int((data.get("usage") or {}).get("total_tokens") or 0)
        text = text.strip()
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise _CallFailed("answer", 0) from None
    if not text and not calls:
        raise _CallFailed("answer", 0)
    return Reply(text, calls, model.label, tokens or estimate_tokens([body, text]))


def estimate_tokens(content) -> int:
    return len(str(content)) // 4


def chat(messages: list, tools: list | None = None, may_use_tools: bool = True,
         max_tokens: int = 1024, seconds: float = CALL_TIMEOUT) -> Reply:
    """Asks the first model that is ready, then the next one. Raises AIUnavailable when none answers."""
    body = {"messages": messages, "max_tokens": max_tokens}
    if tools:
        body.update(tools=tools, tool_choice="auto" if may_use_tools else "none")
    end = time.monotonic() + seconds
    failed = None
    for model in _ready():
        left = end - time.monotonic()
        if left < 1:
            break
        try:
            return _call(model, body, min(CALL_TIMEOUT, left))
        except _CallFailed as e:
            failed = e.kind
            logger.warning(f"{model.label} gave no answer: {e.kind}")
            if e.wait:
                with _lock:
                    _paused[model.id] = (e.kind, time.time() + e.wait)
    raise AIUnavailable(problem() or (
        f"The AI model gave no usable answer. Please try again. {STILL_WORKS}" if failed else
        f"The AI model took too long. Please try again. {STILL_WORKS}"))


def forget_pauses():
    with _lock:
        _paused.clear()
