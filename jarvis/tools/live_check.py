"""Checks the free AI models with real calls: two small ones for each model that has a key.

    uv run python -m tools.live_check

Run it once after putting the keys in .env. It never prints a key and doesn't touch saved data.
"""
import sys

from dotenv import load_dotenv

from app import ai_provider
from app.assistant_tools import definitions

ADVICE = {
    "key": "the key was refused. Check it in jarvis/.env.",
    "daily": "today's free limit is used up. Try again after 5:30 am (India).",
    "minute": "too many calls just now. Try again in a minute.",
    "down": "it could not be reached. Check the internet connection and try again.",
    "request": "it refused the request. For Cloudflare, check the account ID and that the token allows Workers AI.",
    "answer": "it sent an answer Jarvis can't use. Try again.",
}
CHECKS = (
    ("answers", [{"role": "user", "content": "Reply with one short friendly sentence."}], False),
    ("uses tools", [{"role": "system", "content": "Use the tools to answer."},
                    {"role": "user", "content": "Which reminders do I have?"}], True),
)


def check(model) -> bool:
    print(f"\n{model.label}")
    for name, messages, with_tools in CHECKS:
        body = {"messages": messages, "max_tokens": 1024}
        if with_tools:
            body.update(tools=definitions(), tool_choice="auto")
        try:
            reply = ai_provider._call(model, body, ai_provider.CALL_TIMEOUT)
        except ai_provider._CallFailed as e:
            print(f"  FAILED  {name}: {ADVICE.get(e.kind, e.kind)}")
            return False
        called = [c["function"]["name"] for c in reply.tool_calls]
        if with_tools and "list_reminders" not in called:
            print(f"  FAILED  {name}: it answered without looking up the reminders. Try again; if it stays so, this model is a poor fit.")
            return False
        print(f"  ok      {name} ({reply.tokens} tokens)")
    return True


def main() -> int:
    load_dotenv()
    models = ai_provider.chosen_models()
    ready = [m for m in models if ai_provider._address(m)]
    for model in models:
        if model not in ready:
            print(f"{model.label}: not set up (a value is missing or malformed in jarvis/.env)")
    if not ready:
        print("\nNothing to check. Jarvis works without AI until a key is there.")
        return 1
    results = [check(model) for model in ready]
    print("\nAll good." if all(results) else "\nSomething needs attention, see above.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
