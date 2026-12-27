"""The AI models, with a fake network. No key and no real call."""
import json

import httpx
import pytest

from app import ai_provider
from app.ai_provider import AIUnavailable, chat

ACCOUNT = "0123456789abcdef0123456789abcdef"
ASK = [{"role": "user", "content": "hi"}]


def ok(text="Hello.", **message):
    return httpx.Response(200, json={"choices": [{"message": {"content": text, **message}}], "usage": {"total_tokens": 50}})


@pytest.fixture
def network(monkeypatch):
    """network.answers maps a host to a response, an exception or a list of them."""
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-secret")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT)
    monkeypatch.setenv("GROQ_API_KEY", "groq-secret")
    ai_provider.forget_pauses()

    class Network:
        cloudflare, groq = ok("from cloudflare"), ok("from groq")
        requests = []

    net = Network()
    net.requests = []

    def handle(request):
        net.requests.append(request)
        answer = net.cloudflare if "cloudflare" in request.url.host else net.groq
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(ai_provider, "_client", lambda timeout: httpx.Client(
        transport=httpx.MockTransport(handle), timeout=timeout, follow_redirects=False))
    yield net
    ai_provider.forget_pauses()


def hosts(net):
    return [r.url.host for r in net.requests]


def test_main_model_answers(network):
    reply = chat(ASK)
    assert (reply.text, reply.model, reply.tokens) == ("from cloudflare", "gpt-oss-120b on Cloudflare", 50)
    request = network.requests[0]
    assert str(request.url) == f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/v1/chat/completions"
    assert json.loads(request.content)["model"] == "@cf/openai/gpt-oss-120b"
    assert request.headers["authorization"] == "Bearer cf-secret"


DAILY = httpx.Response(429, json={"errors": [{"code": 4006, "message": "you have used up your daily free allocation of 10,000 neurons"}]})


@pytest.mark.parametrize("answer, pauses", [
    (DAILY, True),
    (httpx.Response(429, json={"errors": [{"code": 3040, "message": "out of capacity"}]}), True),
    (httpx.Response(401, json={}), True), (httpx.Response(402, json={}), True), (httpx.Response(503), True),
    (httpx.ConnectError("no"), True), (httpx.ReadTimeout("slow"), True),
    (httpx.Response(302, headers={"location": "https://evil.example/"}), False),
    (ok(""), False), (ok(None), False), (ok("  \n"), False),
    (httpx.Response(200, text="<html>"), False), (httpx.Response(200, json={"choices": []}), False),
    (httpx.Response(200, json=[]), False), (httpx.Response(400, json={}), False),
])
def test_fallback_takes_over(network, answer, pauses):
    network.cloudflare = answer
    assert chat(ASK).text == "from groq"
    assert hosts(network) == ["api.cloudflare.com", "api.groq.com"]
    chat(ASK)
    assert hosts(network).count("api.cloudflare.com") == (1 if pauses else 2)


def test_both_daily_limits_give_the_reset_time(network, monkeypatch):
    monkeypatch.setattr(ai_provider, "_seconds_to_reset", lambda: 3600.0)
    network.cloudflare = DAILY
    network.groq = httpx.Response(429, json={"error": {"message": "Rate limit reached: requests per day (RPD)"}}, headers={"retry-after": "7200"})
    with pytest.raises(AIUnavailable, match=r"Free AI limit reached\. It resets at \d+:\d\d (am|pm)\. .*still work"):
        chat(ASK)
    assert not ai_provider.is_available()
    count = len(network.requests)
    with pytest.raises(AIUnavailable):
        chat(ASK)
    assert len(network.requests) == count  # no call while paused


def test_a_pause_ends(network, monkeypatch):
    network.cloudflare = network.groq = httpx.Response(429, headers={"retry-after": "20"}, json={})
    with pytest.raises(AIUnavailable, match="about 1 min"):
        chat(ASK)
    now = ai_provider.time.time()
    monkeypatch.setattr(ai_provider.time, "time", lambda: now + 21)
    network.cloudflare = ok("back")
    assert ai_provider.problem() is None and chat(ASK).text == "back"


def test_a_refused_key_is_named_but_never_shown(network, caplog):
    network.cloudflare = network.groq = httpx.Response(401, json={"error": "bad key cf-secret"})
    with pytest.raises(AIUnavailable) as error:
        chat(ASK)
    text = str(error.value) + caplog.text + json.dumps(ai_provider.status())
    assert "CLOUDFLARE_API_TOKEN and GROQ_API_KEY" in str(error.value)
    assert "secret" not in text and ACCOUNT not in text


def test_no_key(monkeypatch):
    ai_provider.forget_pauses()
    assert not ai_provider.is_available()
    with pytest.raises(AIUnavailable, match="No AI model is set up"):
        chat(ASK)


@pytest.mark.parametrize("account", ["", "me", "../../evil", ACCOUNT + "/x", "g" * 32])
def test_a_malformed_account_id_is_never_used(network, monkeypatch, account):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", account)
    assert chat(ASK).text == "from groq"
    assert hosts(network) == ["api.groq.com"]


@pytest.mark.parametrize("setting", ["openai:gpt-6", "cloudflare:@cf/other/paid", "groq:openai/gpt-oss-120b-paid", "off", "https://evil.example"])
def test_no_setting_selects_another_model(network, monkeypatch, setting):
    monkeypatch.setenv("JARVIS_AI_MODELS", setting)
    assert ai_provider.chosen_models() == []
    with pytest.raises(AIUnavailable):
        chat(ASK)
    assert network.requests == []


def test_order_is_a_setting_and_ollama_is_off_by_default(monkeypatch):
    assert "ollama" not in ai_provider.DEFAULT_MODELS
    monkeypatch.setenv("JARVIS_AI_MODELS", "ollama:qwen2.5:3b, groq:openai/gpt-oss-120b")
    assert [m.provider for m in ai_provider.chosen_models()] == ["ollama", "groq"]


def test_tool_calls_are_passed_on(network):
    call = {"id": "c1", "type": "function", "function": {"name": "list_reminders", "arguments": "{}"}}
    network.cloudflare = ok(None, tool_calls=[call])
    assert chat(ASK, tools=[{"x": 1}]).tool_calls == [call]
    chat(ASK, tools=[{"x": 1}], may_use_tools=False)
    assert [json.loads(r.content)["tool_choice"] for r in network.requests] == ["auto", "none"]
