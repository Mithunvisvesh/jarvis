"""The MCP server, as a separate process and over HTTP, for current and earlier clients."""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.memory_store import add_fact
from app.reminder_store import add_reminder, load_reminders, save_reminders
from server import app
from tools import mcp_client
from tools.mcp_server import EARLIER_VERSIONS, VERSION, handle_mcp_request

client = TestClient(app)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
META = {"io.modelcontextprotocol/protocolVersion": VERSION, "io.modelcontextprotocol/clientCapabilities": {}}
NAMES = ["get_system_stats", "get_memories", "get_reminders", "get_due_reminders"]


def msg(method, params=None, req_id=1):
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}


def now(method, params=None, meta=META, req_id=1):
    return msg(method, {**(params or {}), "_meta": meta}, req_id)


def talk(*lines):
    """Starts the server the way another app would, and returns its answers."""
    text = "".join((line if isinstance(line, str) else json.dumps(line, ensure_ascii=False)) + "\n" for line in lines)
    done = subprocess.run([sys.executable, "-m", "tools.mcp_server"], input=text.encode("utf-8"),
                          capture_output=True, cwd=ROOT, timeout=60)
    assert done.returncode == 0, done.stderr
    return [json.loads(line) for line in done.stdout.decode("utf-8").splitlines()]


def test_an_earlier_client_connects_and_calls_a_tool():
    add_fact("I like chai ☕")
    replies = talk(
        msg("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}),
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        msg("ping", req_id=2),
        msg("tools/list", req_id="three"),
        msg("tools/call", {"name": "get_memories"}, req_id=4),
        msg("tools/call", {"name": "gibt es nicht ü"}, req_id=5),
        "this is not JSON",
    )
    assert [r.get("id") for r in replies] == [1, 2, "three", 4, 5, None]  # no answer to the notification
    assert replies[0]["result"]["protocolVersion"] == "2025-11-25"
    assert replies[0]["result"]["capabilities"] == {"tools": {}}
    assert replies[0]["result"]["serverInfo"]["name"] == "jarvis"
    assert replies[1]["result"] == {}
    tools = replies[2]["result"]["tools"]
    assert [t["name"] for t in tools] == NAMES
    assert all(t["inputSchema"]["type"] == "object" and t["annotations"]["readOnlyHint"] for t in tools)
    called = replies[3]["result"]
    assert called["isError"] is False
    assert called["structuredContent"]["facts"][0]["fact"] == "I like chai ☕"
    assert json.loads(called["content"][0]["text"]) == called["structuredContent"]
    assert replies[4]["error"]["code"] == -32602 and "ü" in replies[4]["error"]["message"]
    assert replies[5]["error"]["code"] == -32700


def test_a_current_client_needs_no_first_step():
    found, listed, called = talk(
        now("server/discover"), now("tools/list", req_id=2), now("tools/call", {"name": "get_reminders", "arguments": {}}, req_id=3))
    assert found["result"]["supportedVersions"] == [VERSION]
    assert [t["name"] for t in listed["result"]["tools"]] == NAMES
    for reply in (found, listed):
        assert reply["result"]["ttlMs"] > 0 and reply["result"]["cacheScope"] == "public"
    for reply in (found, listed, called):
        assert reply["result"]["resultType"] == "complete"
        assert reply["result"]["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "jarvis"
    assert called["result"]["structuredContent"] == {"reminders": []}


@pytest.mark.parametrize("wanted, given", [(v, v) for v in EARLIER_VERSIONS] + [("2019-01-01", "2025-11-25"), (None, "2025-11-25")])
def test_an_earlier_client_gets_its_own_version_or_the_newest(wanted, given):
    assert handle_mcp_request(msg("initialize", {"protocolVersion": wanted}))["result"]["protocolVersion"] == given


@pytest.mark.parametrize("message, code", [
    (now("tools/list", meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"}), -32022),
    (now("tools/list", meta={"io.modelcontextprotocol/protocolVersion": VERSION}), -32602),
    (now("tools/list", meta={"io.modelcontextprotocol/clientCapabilities": {}}), -32602),
    (msg("server/discover"), -32602),
    (now("ping"), -32601),
    (now("initialize"), -32601),
    (msg("resources/list"), -32601),
    (msg("tools/call", {"name": "delete_everything"}), -32602),
    (msg("tools/call", {"name": ["get_memories"]}), -32602),
    (msg("tools/call", {"name": "get_memories", "arguments": [1]}), -32602),
    ({"jsonrpc": "2.0", "id": 1, "method": "ping", "params": [1]}, -32602),
    ({"id": 1, "method": "ping"}, -32600),
    ({"jsonrpc": "2.0", "id": None, "method": "ping"}, -32600),
    ({"jsonrpc": "2.0", "id": True, "method": "ping"}, -32600),
    ({"jsonrpc": "2.0", "id": 1}, -32600),
    ([], -32600), ("ping", -32600), (None, -32600),
])
def test_a_wrong_request_gets_a_clear_error(message, code):
    assert handle_mcp_request(message)["error"]["code"] == code


def test_a_notification_is_never_answered():
    assert handle_mcp_request({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 1}}) is None
    assert handle_mcp_request({"jsonrpc": "2.0", "method": "tools/list", "params": {"_meta": META}}) is None


def test_several_messages_at_once():
    note = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    assert [r.get("id") for r in handle_mcp_request([msg("ping"), note, msg("ping", req_id=2), 7])] == [1, 2, None]
    assert handle_mcp_request([note]) is None


def test_a_current_message_cannot_hide_in_a_group():
    reply = post([now("tools/call", {"name": "get_reminders"})], headers("tools/list", version="2025-03-26"))
    assert [r["error"]["code"] for r in reply.json()] == [-32600]


def test_another_app_gets_the_data_folder_from_the_settings(tmp_path):
    (tmp_path / "facts.json").write_text('{"facts": [{"id": "1", "fact": "from the other folder", "created_at": "2026-01-01"}]}')
    start = ("import dotenv, os, runpy, sys; dotenv.load_dotenv = lambda *a, **k: os.environ.update(JARVIS_DATA_DIR=sys.argv[1]); "
             "runpy.run_module('tools.mcp_server', run_name='__main__')")
    done = subprocess.run([sys.executable, "-c", start, str(tmp_path)], cwd=ROOT, capture_output=True, timeout=60,
                          input=json.dumps(msg("tools/call", {"name": "get_memories"})).encode())
    assert b"from the other folder" in done.stdout, done.stderr


@pytest.mark.parametrize("args, reason", [
    ({"current_dt": "tomorrow"}, "current_dt must be"), ({"current_dt": 5}, "current_dt must be"), ({"when": "now"}, "Unknown argument: when")])
def test_a_wrong_argument_is_explained_to_the_model(args, reason):
    result = handle_mcp_request(msg("tools/call", {"name": "get_due_reminders", "arguments": args}))["result"]
    assert result["isError"] is True and reason in result["content"][0]["text"]


def test_a_time_from_another_time_zone_is_converted():
    add_reminder("walk", "daily", "08:00")
    reminders = load_reminders()
    reminders[0]["created_at"] = "2026-01-01T00:00:00"
    save_reminders(reminders)
    due = lambda dt: handle_mcp_request(msg("tools/call", {
        "name": "get_due_reminders", "arguments": {"current_dt": dt.isoformat()}}))["result"]["structuredContent"]["reminders"]
    local = datetime(2026, 1, 5, 8, 30)
    for offset in (-9, 0, 12):
        zone = timezone(timedelta(hours=offset))
        assert due(local.astimezone(zone)) == due(local)
    assert [r["title"] for r in due(local)] == ["walk"]


def test_jarvis_itself_uses_the_separate_process(monkeypatch):
    def not_direct(*_):
        raise AssertionError("the separate process did not answer")
    monkeypatch.setattr(mcp_client, "handle_mcp_request", not_direct)
    assert set(mcp_client.call_mcp_tool("get_system_stats")) >= {"cpuLoad", "ramLoad", "diskLoad", "gpuLoad"}
    with pytest.raises(RuntimeError, match="current_dt must be"):
        mcp_client.call_mcp_tool("get_due_reminders", {"current_dt": "tomorrow"})
    with pytest.raises(RuntimeError, match="Unknown tool"):
        mcp_client.call_mcp_tool("nothing")


# --- Over HTTP ---

def headers(method, name=None, version=VERSION):
    return {"MCP-Protocol-Version": version, "Mcp-Method": method, **({"Mcp-Name": name} if name else {})}


def post(message, sent=None):
    return client.post("/api/mcp", json=message, headers=sent)


def test_http_for_an_earlier_client():
    assert post(msg("initialize", {"protocolVersion": "2025-06-18"})).json()["result"]["protocolVersion"] == "2025-06-18"
    accepted = post({"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert (accepted.status_code, accepted.content) == (202, b"")
    sent = {"MCP-Protocol-Version": "2025-06-18"}
    assert len(post(msg("tools/list"), sent).json()["result"]["tools"]) == 4
    assert post(msg("nothing"), sent).status_code == 200
    assert post(msg("tools/list"), {"MCP-Protocol-Version": "1900-01-01"}).status_code == 400
    assert client.get("/api/mcp").status_code == 405


def test_http_for_a_current_client():
    call = now("tools/call", {"name": "get_memories"})
    assert post(call, headers("tools/call", "get_memories")).json()["result"]["structuredContent"] == {"facts": []}
    assert post(call, headers("tools/call", "=?base64?Z2V0X21lbW9yaWVz?=")).status_code == 200


@pytest.mark.parametrize("message, sent, status, code", [
    (now("tools/list"), None, 400, -32020),
    (now("tools/list"), headers("tools/call"), 400, -32020),
    (now("tools/list"), headers("tools/list", version="2025-11-25"), 400, -32020),
    (now("tools/call", {"name": "get_memories"}), headers("tools/call"), 400, -32020),
    (now("tools/call", {"name": "get_memories"}), headers("tools/call", "get_reminders"), 400, -32020),
    (now("tools/call", {"name": "get_memories"}), headers("tools/call", "=?base64?!!?="), 400, -32020),
    (msg("tools/list"), headers("tools/list"), 400, -32602),
    (now("resources/list"), headers("resources/list"), 404, -32601),
    (now("tools/list", meta={**META, "io.modelcontextprotocol/protocolVersion": "1900-01-01"}),
     headers("tools/list", version="1900-01-01"), 400, -32022),
])
def test_http_refuses_a_request_that_does_not_fit_its_headers(message, sent, status, code):
    reply = post(message, sent)
    assert (reply.status_code, reply.json()["error"]["code"]) == (status, code)


@pytest.mark.parametrize("message", [
    msg("ping", req_id="\ud800"), msg("\ud800"), msg("tools/call", {"name": "\ud800"})])
def test_http_survives_half_a_character(message):
    reply = client.post("/api/mcp", content=json.dumps(message))
    assert reply.status_code == 200 and reply.headers["content-type"] == "application/json"


def test_http_with_broken_json_and_from_another_site():
    broken = client.post("/api/mcp", content=b"{")
    assert (broken.status_code, broken.json()["error"]["code"]) == (400, -32700)
    assert post(msg("tools/list"), {"origin": "https://evil.example"}).status_code == 403
