"""The live check itself, with a pretend model."""
from app import ai_provider
from app.ai_provider import Reply, _CallFailed
from tools import live_check


def test_without_keys(capsys):
    assert live_check.main() == 1
    assert "not set up" in capsys.readouterr().out


def test_good_bad_and_no_tool_use(monkeypatch, capsys):
    monkeypatch.setenv("GROQ_API_KEY", "gsk-secret")
    call = {"id": "1", "type": "function", "function": {"name": "list_reminders", "arguments": "{}"}}
    monkeypatch.setattr(ai_provider, "_call", lambda m, body, t: Reply("Hi", [call] if "tools" in body else [], m.label, 9))
    assert live_check.main() == 0

    monkeypatch.setattr(ai_provider, "_call", lambda m, body, t: Reply("Hi", [], m.label, 9))
    assert live_check.main() == 1

    def refuse(*args):
        raise _CallFailed("key", 600)

    monkeypatch.setattr(ai_provider, "_call", refuse)
    assert live_check.main() == 1
    out = capsys.readouterr().out
    assert "All good" in out and "without looking up" in out and "key was refused" in out and "secret" not in out
