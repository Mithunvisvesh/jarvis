"""The AI with its tools, from the chat endpoint to the saved data. The model's replies are scripted."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app import ai_provider, assistant, confirmations
from app.ai_provider import Reply, _CallFailed
from app.assistant import needs_ai
from app.memory_store import add_fact, add_mission, load_memory, load_missions
from app.reminder_store import add_reminder, load_reminders
from app.router import classify
from server import app

client = TestClient(app)


def use(name, call_id="c1", **args):
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


class Script:
    """Plays the model's part: each entry is a text, a list of tool calls, an error, or a function of the messages."""

    def __init__(self):
        self.steps, self.seen, self.models = [], [], []

    def __call__(self, model, body, timeout):
        self.seen.append(json.loads(json.dumps(body)))
        self.models.append(model.provider)
        step = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        if callable(step):
            step = step(body["messages"])
        if isinstance(step, Exception):
            raise step
        return Reply(step, [], model.label, 100) if isinstance(step, str) else Reply("", step, model.label, 100)

    def result(self, index=-1):
        return json.loads([m for m in self.seen[-1]["messages"] if m["role"] == "tool"][index]["content"])


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "x")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "a" * 32)
    monkeypatch.setenv("GROQ_API_KEY", "x")
    ai_provider.forget_pauses()
    script = Script()
    monkeypatch.setattr(ai_provider, "_call", script)
    yield script
    ai_provider.forget_pauses()


def ask(prompt, **extra):
    response = client.post("/api/chat", json={"prompt": prompt, "session_id": str(uuid.uuid4()), **extra})
    assert response.status_code == 200
    return response.json()


def test_moving_a_reminder_and_ticking_a_task(model):
    rem = add_reminder("gym", "daily", "18:00")
    mission = add_mission("Mission: Exam", "exam", ["read", "practise"])
    model.steps = [
        [use("list_reminders", "a"), use("list_missions", "b")],
        [use("change_reminder", "c", id=rem["id"][:8], when="7 PM"),
         use("finish_task", "d", mission_id=mission["id"][:8], task_id=mission["tasks"][0]["id"][:8], done=True)],
        "Your gym reminder is at 7 PM now, and the first task is done.",
    ]
    answer = ask("Move my gym reminder to 7 and tick off the first task")
    assert answer["message"].startswith("Your gym reminder")
    assert answer["model"] == "gpt-oss-120b on Cloudflare"
    assert "every day at 7:00 PM" in answer["action_taken"] and "Ticked off \"read\"" in answer["action_taken"]
    saved = load_reminders()[0]
    assert (saved["time"], saved["type"]) == ("19:00", "daily")
    assert [t["completed"] for t in load_missions()[0]["tasks"]] == [True, False]


def test_one_tool_at_a_time_is_enough_for_two_changes(model):
    """The real model works like this. Four calls were too few."""
    rem = add_reminder("gym", "daily", "18:00")
    mission = add_mission("Mission: Exam", "exam", ["read", "practise"])
    model.steps = [
        [use("list_reminders", "a")],
        [use("list_missions", "b")],
        [use("change_reminder", "c", id=rem["id"][:8], when="every day at 7:00 PM")],
        [use("finish_task", "d", mission_id=mission["id"][:8], task_id=mission["tasks"][0]["id"][:8], done=True)],
        "Both are done.",
    ]
    answer = ask("Move my gym reminder to 7 and tick off the first task")
    assert answer["message"] == "Both are done."
    assert load_reminders()[0]["time"] == "19:00" and load_missions()[0]["tasks"][0]["completed"]


def test_running_out_of_steps_says_what_was_done(model):
    """Groq refuses the call when the model wants a tool in the last step, where none is allowed."""
    rem = add_reminder("gym", "daily", "18:00")
    model.steps = [[use("change_reminder", "a", id=rem["id"][:8], when="7 PM")]] \
        + [[use("list_reminders", f"b{i}")] for i in range(assistant.MAX_CALLS - 2)] + [_CallFailed("request", 0)]
    answer = ask("Move my gym reminder to 7 and tick off the first task")
    assert "every day at 7:00 PM" in answer["message"] and "too many steps" in answer["message"]


def test_a_reminder_that_exists_is_not_added_again(model):
    """The real model did this for "Set gym reminder to 7 pm"."""
    rem = add_reminder("Water the plants", "daily", "18:00")
    model.steps = [
        [use("add_reminder", "a", title="water plants", when="today at 11:59 PM")],
        lambda messages: [use("change_reminder", "b", id=rem["id"][:8], when="7 PM")] if rem["id"][:8] in messages[-1]["content"] else "?",
        "Moved.",
    ]
    assert ask("Set water plants reminder to 7 pm")["message"] == "Moved."
    assert [(r["title"], r["type"], r["time"]) for r in load_reminders()] == [("Water the plants", "daily", "19:00")]


def test_a_repeating_reminder_does_not_become_a_single_one(model):
    """The real model passed on "today at 7 PM" for a daily reminder."""
    rem = add_reminder("gym", "daily", "18:00")
    model.steps = [
        [use("change_reminder", "a", id=rem["id"][:8], when="today at 11:59 PM")],
        lambda messages: [use("change_reminder", "b", id=rem["id"][:8], when="7 PM")] if "repeats" in messages[-1]["content"] else "?",
        "Moved.",
    ]
    assert ask("Set gym reminder to 7 pm")["message"] == "Moved."
    assert [(r["type"], r["time"]) for r in load_reminders()] == [("daily", "19:00")]


def test_the_free_limit_in_the_last_step_is_named(model):
    rem = add_reminder("gym", "daily", "18:00")
    model.steps = [[use("change_reminder", "a", id=rem["id"][:8], when="7 PM")]] \
        + [[use("list_reminders", f"b{i}")] for i in range(assistant.MAX_CALLS - 2)] + [_CallFailed("daily", 3600)]
    answer = ask("Move my gym reminder to 7 and tick off the first task")
    assert "every day at 7:00 PM" in answer["message"] and "Free AI limit reached" in answer["message"]


def test_the_model_gets_the_date_matching_memories_and_history(model):
    add_fact("My exam is on 12 January")
    add_fact("I like dark chocolate")
    model.steps = ["You have time."]
    ask("Do I have enough time before the exam?", recent_messages=[
        {"role": "user", "text": "hello"}, {"role": "assistant", "text": "SECRET", "local_only": True}])
    system, *rest = model.seen[0]["messages"]
    assert assistant.datetime.now().strftime("%d %B %Y") in system["content"]
    assert "12 January" in system["content"] and "chocolate" not in system["content"]
    assert [m["content"] for m in rest] == ["hello", "Do I have enough time before the exam?"]
    assert "SECRET" not in json.dumps(model.seen)


@pytest.mark.parametrize("call, expected", [
    (use("format_disk"), "no tool called"),
    (use("add_reminder", title="x", when="banana"), "can't read that time"),
    (use("add_reminder", title="x"), "Wrong or missing"),
    (use("add_reminder", title="x", when="today at 5 PM", run="rm"), "Wrong or missing"),
    (use("add_reminder", title=5, when="tomorrow at 5 PM"), "non-empty text"),
    (use("change_reminder", id="zzz", title="x"), "no reminder"),
    (use("finish_reminder", id="", done=True), "no reminder"),
    (use("snooze_reminder", id="nope", minutes="ten"), "no reminder"),
    (use("add_mission", title="x", tasks="read"), "list of 1 to 10"),
    (use("add_mission", title="x", tasks=[]), "list of 1 to 10"),
    (use("ask_to_delete", kind="everything", id="x"), "kind must be"),
    ({"id": "c", "type": "function", "function": {"name": "add_reminder", "arguments": "{broken"}}, "JSON object"),
    ({"id": "c", "type": "function", "function": {"name": "add_reminder", "arguments": "[1]"}}, "JSON object"),
])
def test_bad_calls_change_nothing_and_are_explained_to_the_model(model, call, expected):
    model.steps = [[call], "I could not do that."]
    answer = ask("Do something clever")
    assert expected in model.result()["error"]
    assert answer["message"] == "I could not do that." and answer["action_taken"] is None
    assert load_reminders() == [] and load_missions() == [] and load_memory()["facts"] == []


def test_an_endless_loop_stops(model):
    model.steps = [lambda messages: [use("list_reminders", f"c{len(messages)}")]]
    answer = ask("Tell me a story")
    assert len(model.seen) == assistant.MAX_CALLS
    assert model.seen[-1]["tool_choice"] == "none"
    assert answer["status"] == "success" and answer["message"]


def test_many_changes_are_capped(model):
    model.steps = [[use("remember", f"c{i}", fact=f"{word} is number {i}") for i, word in enumerate(
        ["apple", "river", "guitar", "window", "planet", "bicycle", "hospital", "zebra"])], "Done."]
    ask("Tell me what you can save")
    assert len(load_memory()["facts"]) == 6


def test_token_limit(model, monkeypatch):
    monkeypatch.setattr(assistant, "MAX_TOKENS", 1500)
    model.steps = [[use("remember", fact="x is y")], "never reached"]
    answer = ask("Please keep in mind that x is y, thanks a lot")
    assert len(model.seen) == 1
    assert "Remembered: \"x is y\"" in answer["message"]


@pytest.mark.parametrize("same_words", [True, False])
def test_provider_change_after_an_action_does_not_repeat_it(model, same_words):
    second = use("add_reminder", "c2", title="call home", when="tomorrow at 5 PM")
    model.steps = [
        [use("add_reminder", title="call home", when="tomorrow at 5 PM")],
        _CallFailed("daily", 3600),
        [second] if same_words else "Added.",
        "Added.",
    ]
    ask("Could you maybe set something up for calling home tomorrow at five")
    assert model.models[:3] == ["cloudflare", "cloudflare", "groq"]
    assert "call home" in json.dumps(model.seen[2]["messages"])  # the second model knows what was done
    assert len(load_reminders()) == 1


def test_limit_after_an_action_is_confirmed_locally(model):
    model.steps = [[use("remember", fact="The wifi is in the blue notebook")], _CallFailed("daily", 3600)]
    answer = ask("Keep in mind where the wifi password is: the blue notebook")
    assert "Remembered: \"The wifi is in the blue notebook\"." in answer["message"]
    assert "Free AI limit reached" in answer["message"]
    assert len(load_memory()["facts"]) == 1


def test_limit_before_an_action_lets_the_rules_do_it(model):
    model.steps = [_CallFailed("daily", 3600)]
    answer = ask("Remind me to call home at 5 PM and tell me a joke")
    assert len(load_reminders()) == 1 and answer["model"] is None
    assert "Free AI limit reached" in ask("Tell me a joke")["message"]


def test_nothing_is_deleted_without_the_click(model):
    rem = add_reminder("gym", "daily", "18:00")
    model.steps = [[use("ask_to_delete", kind="reminder", id=rem["id"][:8])], "Click Delete to confirm."]
    card = ask("Delete my gym reminder")["confirm"]
    assert card["title"] == "gym" and len(load_reminders()) == 1
    assert client.post("/api/confirm/wrong").status_code == 404
    assert len(load_reminders()) == 1
    assert client.post(f"/api/confirm/{card['id']}").json()["deleted"] is True
    assert load_reminders() == []
    assert client.post(f"/api/confirm/{card['id']}").status_code == 404


def test_keep_and_old_cards(model, monkeypatch):
    rem = add_reminder("gym", "daily", "18:00")
    card = confirmations.ask_to_delete("reminder", rem["id"], "gym")
    client.delete(f"/api/confirm/{card['id']}")
    assert client.post(f"/api/confirm/{card['id']}").status_code == 404
    card = confirmations.ask_to_delete("reminder", rem["id"], "gym")
    now = confirmations.time.monotonic()
    monkeypatch.setattr(confirmations.time, "monotonic", lambda: now + 601)
    assert confirmations.confirm(card["id"]) is None
    assert len(load_reminders()) == 1


def test_a_failing_store_is_not_reported_as_saved(model, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("app.memory_store.write_json", fail)
    model.steps = [[use("remember", fact="x is y")], "It was not saved."]
    answer = ask("Please keep in mind that x is y for me")
    assert "not saved" in model.result()["error"] and answer["action_taken"] is None


def test_mission_from_chat_is_planned_by_the_model(model):
    model.steps = ['Here you go:\n["Read chapter 1", "Do the exercises", 5, ""]']
    answer = ask("Help me finish my capstone")
    assert [t["text"] for t in load_missions()[0]["tasks"]] == ["Read chapter 1", "Do the exercises"]
    assert "Read chapter 1" in answer["message"] and len(model.seen) == 1


@pytest.mark.parametrize("prompt, expected", [
    ("hi", False), ("good morning Jarvis", False), ("check system diagnostics", False), ("show my reminders", False),
    ("Remind me tomorrow at 5 PM to do coding", False), ("Remember that my exam is on Monday", False),
    ("Help me finish my capstone", False), ("Remind me to walk at 25:99", False),
    ("Remind me to buy bread and milk at 6 PM", False),
    ("Remind me to call home", True), ("Why is my CPU load so high?", True), ("What is recursion?", True),
    ("When is my exam?", True), ("Move my gym reminder to 7", True),
    ("Remind me to walk at 5 PM and tick off the first task", True),
])
def test_ai_is_only_used_where_the_rules_are_not_enough(prompt, expected):
    assert needs_ai(classify(prompt), prompt) is expected


def test_no_simple_request_reaches_the_model(model):
    model.steps = [AssertionError("called")]
    for prompt in ("hi", "check system diagnostics", "show my reminders", "Remind me at 5 PM to rest", "Remember that I like tea"):
        assert ask(prompt)["model"] is None
    assert model.seen == []


def test_the_same_message_sent_twice_acts_once(model):
    model.steps = [[use("remember", fact="x is y")], "Noted."]
    body = {"session_id": "same", "message_id": "m1"}
    first = client.post("/api/chat", json={"prompt": "Please keep in mind that x is y for me", **body}).json()
    again = client.post("/api/chat", json={"prompt": "Please keep in mind that x is y for me", **body}).json()
    assert first == again and len(model.seen) == 2
