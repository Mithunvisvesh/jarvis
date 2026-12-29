"""Jarvis's MCP server: four read-only tools over the Model Context Protocol.

It speaks the current version, where every request carries its own version, and the earlier
ones, where a client first sends "initialize". See https://modelcontextprotocol.io.
"""
import base64
import json
import sys
from datetime import datetime

if __name__ == "__main__":
    # Started by another app: use the same settings as Jarvis. app.config reads them when it is imported
    from dotenv import load_dotenv
    load_dotenv()

from tools.telemetry_server import get_system_stats
from app.memory_store import load_memory
from app.reminder_store import load_reminders, get_due_reminders

VERSION = "2026-07-28"
EARLIER_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
SERVER_INFO = {"name": "jarvis", "title": "Jarvis", "version": "0.1.0"}
INSTRUCTIONS = "Reads the user's own reminders and memories, and how their computer is doing. No tool changes anything."

META_VERSION = "io.modelcontextprotocol/protocolVersion"
META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
META_SERVER = "io.modelcontextprotocol/serverInfo"

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
HEADER_MISMATCH = -32020
UNSUPPORTED_VERSION = -32022

NO_ARGUMENTS = {"type": "object", "additionalProperties": False}


def _due_reminders(current_dt: str = None) -> dict:
    now = None
    if current_dt is not None:
        try:
            now = datetime.fromisoformat(current_dt)
        except (TypeError, ValueError):
            raise ValueError("current_dt must be a date and time like 2026-12-31T09:00:00.") from None
        if now.tzinfo:
            now = now.astimezone().replace(tzinfo=None)  # reminders are kept in local time
    return {"reminders": get_due_reminders(now)}


# name -> (title, description, arguments, function). A function returns a JSON object.
TOOLS = {
    "get_system_stats": (
        "System readings",
        "CPU, RAM, disk and GPU load in percent, and the CPU temperature in Celsius. A value is null when this computer can't report it.",
        NO_ARGUMENTS, get_system_stats),
    "get_memories": (
        "Memories", "All facts the user asked Jarvis to remember.",
        NO_ARGUMENTS, load_memory),
    "get_reminders": (
        "Reminders", "All reminders, including finished ones.",
        NO_ARGUMENTS, lambda: {"reminders": load_reminders()}),
    "get_due_reminders": (
        "Due reminders", "Reminders whose time has come and that nobody has dealt with yet.",
        {"type": "object", "additionalProperties": False, "properties": {"current_dt": {
            "type": "string", "description": "Look at this date and time instead of now, for example 2026-12-31T09:00:00"}}},
        _due_reminders),
}


class McpError(Exception):
    def __init__(self, code: int, message: str, data: dict = None):
        super().__init__(message)
        self.error = {"code": code, "message": message, **({"data": data} if data else {})}


def error_reply(req_id, error: dict) -> dict:
    # A reply without an ID is only for messages whose ID could not be read
    return {"jsonrpc": "2.0", **({} if req_id is None else {"id": req_id}), "error": error}


def _list_tools() -> dict:
    return {"tools": [
        {"name": name, "title": title, "description": description, "inputSchema": schema,
         "annotations": {"readOnlyHint": True, "openWorldHint": False}}
        for name, (title, description, schema, _) in TOOLS.items()
    ]}


def _call_tool(params: dict) -> dict:
    name, args = params.get("name"), params.get("arguments")
    if not isinstance(name, str) or name not in TOOLS:
        raise McpError(INVALID_PARAMS, f"Unknown tool: {name}")
    if args is not None and not isinstance(args, dict):
        raise McpError(INVALID_PARAMS, "arguments must be an object")
    _, _, schema, function = TOOLS[name]
    try:
        unknown = set(args or {}) - set(schema.get("properties", {}))
        if unknown:
            raise ValueError(f"Unknown argument: {', '.join(sorted(unknown))}")
        result = function(**(args or {}))
    except Exception as e:
        # A failed tool is a normal result, so that the model can read the reason
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "structuredContent": result, "isError": False}


def _meta(message) -> dict:
    params = message.get("params") if isinstance(message, dict) else None
    meta = params.get("_meta") if isinstance(params, dict) else None
    return meta if isinstance(meta, dict) else {}


def _is_current(message) -> bool:
    """Whether a message follows the current version, in which each request says its version."""
    meta = _meta(message)
    return META_VERSION in meta or META_CAPABILITIES in meta or (
        isinstance(message, dict) and message.get("method") == "server/discover")


def _unsupported(version) -> McpError:
    return McpError(UNSUPPORTED_VERSION, "Unsupported protocol version",
                    {"supported": [VERSION], "requested": str(version)})


def _answer(method: str, params: dict, meta: dict) -> dict:
    """Current version: nothing is remembered between requests."""
    if META_VERSION not in meta:
        raise McpError(INVALID_PARAMS, f"_meta is missing {META_VERSION}")
    if meta[META_VERSION] != VERSION:
        raise _unsupported(meta[META_VERSION])
    if not isinstance(meta.get(META_CAPABILITIES), dict):
        raise McpError(INVALID_PARAMS, f"_meta is missing {META_CAPABILITIES}")

    cache = {"ttlMs": 3600000, "cacheScope": "public"}  # the tool list never changes while running
    if method == "server/discover":
        result = {"supportedVersions": [VERSION], "capabilities": {"tools": {}}, "instructions": INSTRUCTIONS, **cache}
    elif method == "tools/list":
        result = {**_list_tools(), **cache}
    elif method == "tools/call":
        result = _call_tool(params)
    else:
        raise McpError(METHOD_NOT_FOUND, f"Method not found: {method}")
    return {"resultType": "complete", **result, "_meta": {META_SERVER: SERVER_INFO}}


def _answer_earlier(method: str, params: dict) -> dict:
    """Earlier versions, which start with "initialize"."""
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return {"protocolVersion": wanted if wanted in EARLIER_VERSIONS else EARLIER_VERSIONS[0],
                "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}
    if method == "ping":
        return {}
    if method == "tools/list":
        return _list_tools()
    if method == "tools/call":
        return _call_tool(params)
    raise McpError(METHOD_NOT_FOUND, f"Method not found: {method}")


def handle_mcp_request(message, current: bool = False) -> dict | list | None:
    """Answers one MCP message. Returns None for a notification, which gets no answer."""
    if isinstance(message, list) and message and not current:  # version 2025-03-26 allows several at once
        # A message of the current version is not allowed here: it would skip the check of the HTTP headers
        allowed = [m if isinstance(m, dict) and not _is_current(m) else None for m in message]
        replies = [reply for m in allowed if (reply := handle_mcp_request(m))]
        return replies or None

    req_id = message.get("id") if isinstance(message, dict) else None
    if isinstance(req_id, bool) or not isinstance(req_id, (str, int)):
        req_id = None
    try:
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            raise McpError(INVALID_REQUEST, "Not a JSON-RPC 2.0 request")
        if "id" not in message:
            return None
        if req_id is None:
            raise McpError(INVALID_REQUEST, "The ID must be a string or a whole number")
        params = message.get("params", {})
        if not isinstance(params, dict):
            raise McpError(INVALID_PARAMS, "params must be an object")
        if current or _is_current(message):
            result = _answer(message["method"], params, _meta(message))
        else:
            result = _answer_earlier(message["method"], params)
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except McpError as e:
        return error_reply(req_id, e.error)


def _header_text(value: str) -> str:
    """Decodes a header that a client had to send as Base64."""
    if value.startswith("=?base64?") and value.endswith("?="):
        try:
            return base64.b64decode(value[9:-2], validate=True).decode("utf-8")
        except ValueError:
            pass
    return value


def handle_mcp_http(message, headers) -> tuple:
    """The same over HTTP. Returns the status and the answer. `headers` ignores upper and lower case."""
    version = headers.get("mcp-protocol-version")
    current = _is_current(message) or version == VERSION
    has_id = isinstance(message, dict) and "id" in message
    try:
        if not current and version is not None and version not in EARLIER_VERSIONS:
            raise _unsupported(version)
        if current and has_id:
            # The headers must repeat what the body says, so that a proxy and Jarvis see the same request
            params = message.get("params") if isinstance(message.get("params"), dict) else {}
            expected = {"MCP-Protocol-Version": _meta(message).get(META_VERSION, version), "Mcp-Method": message.get("method")}
            if message.get("method") == "tools/call":
                expected["Mcp-Name"] = params.get("name")
            for name, value in expected.items():
                sent = headers.get(name.lower())
                if sent is None or _header_text(sent) != value:
                    raise McpError(HEADER_MISMATCH, f"Header mismatch: {name} does not match the request")
    except McpError as e:
        req_id = message.get("id") if has_id else None
        return 400, error_reply(req_id if isinstance(req_id, (str, int)) and not isinstance(req_id, bool) else None, e.error)

    reply = handle_mcp_request(message, current)
    if reply is None:
        return 202, None
    code = reply["error"]["code"] if isinstance(reply, dict) and "error" in reply else None
    if code == INVALID_REQUEST or (current and code is not None):
        return (404 if code == METHOD_NOT_FOUND else 400), reply
    return 200, reply


def parse_message(text: str | bytes):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise McpError(PARSE_ERROR, "Not valid JSON") from None


def run_stdio_server():
    """Reads one message per line from standard input and writes the answers to standard output."""
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    out = sys.stdout
    out.reconfigure(encoding="utf-8", newline="\n")
    sys.stdout = sys.stderr  # only MCP messages may go to standard output
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            reply = handle_mcp_request(parse_message(line))
        except McpError as e:
            reply = error_reply(None, e.error)
        if reply is not None:
            print(json.dumps(reply), file=out, flush=True)

if __name__ == "__main__":
    run_stdio_server()
