"""Lets only Jarvis's own pages talk to the API.

Any website open in the browser can send requests to localhost. The browser says where a
request comes from, so requests from other sites are refused before they reach the app.
"""
import os
from urllib.parse import urlsplit

from starlette.responses import JSONResponse

_PORTS = (5173, 4173, 8001)
_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _extra(name: str) -> set:
    return {v.strip().rstrip("/") for v in os.environ.get(name, "").split(",") if v.strip()}


def allowed_origins() -> list:
    own = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in _PORTS}
    return sorted(own | _extra("JARVIS_ALLOWED_ORIGINS"))


def allowed_hosts() -> set:
    return _HOSTS | _extra("JARVIS_ALLOWED_HOSTS")


def refusal(headers: dict) -> str | None:
    """Returns why a request is refused, or None when it may continue."""
    try:
        host = urlsplit(f"//{headers.get('host', '')}").hostname
    except ValueError:
        host = None
    if host not in allowed_hosts():
        return "Unknown host."
    origin = headers.get("origin")
    if origin is not None:
        return None if origin in allowed_origins() else "This site may not use Jarvis."
    if headers.get("sec-fetch-site") == "cross-site":
        return "This site may not use Jarvis."
    return None


class LocalGuard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
            reason = refusal(headers)
            if reason:
                await JSONResponse({"detail": reason}, status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)
