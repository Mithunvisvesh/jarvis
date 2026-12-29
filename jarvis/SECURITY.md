# Security

JARVIS is made for one person on their own computer. It has no login, so **don't put it on the internet or on a shared network**.

## 1. What protects your data

- **Only Jarvis's own pages can use the API.** `app/local_guard.py` refuses requests from other websites and for unknown host names. This doesn't stop other programs on the same computer.
- **Your data stays in files on your computer**, in `data/` and `logs/`. Git ignores both folders. The files are not encrypted.
- **AI answers do leave the computer.** For a question that uses AI, the provider (Cloudflare or Groq) gets your message, the short profile in `app/config.py`, the last few chat messages, and the memories, reminders, missions or readings the answer needs. Without a key, nothing is sent.
- **The daily briefing is never sent.** Passages from your notes are sent only if you set `JARVIS_NOTES_TO_CLOUD` to `true`.
- **Other apps:** if you connect one to the MCP server, it can read your reminders and memories, and may send them to its own AI. Nothing is connected by default.
- **Voice:** the browser turns speech into text. Chrome sends the sound to Google for that.
- **Keys** are read from `.env`, which Git and the Docker image leave out.

## 2. What limits the AI

- It can use only the tools listed in `app/assistant_tools.py`. Every value is checked. There is no tool for running commands, changing files or sending messages.
- Deleting something, or opening something from your list, needs your click on a card.
- Each question has limits for model calls, tool calls, changes, tokens and time.
- A keyword check in `app/chat_service.py` refuses obvious attempts to override the instructions, such as "ignore previous". It is easy to get around, so the points above are the real protection.

## 3. Checks

- `.pre-commit-config.yaml` sets up a Semgrep security scan. It runs only where [pre-commit](https://pre-commit.com/) is installed; nothing enforces it.
- Known problems in front-end packages: run `npm audit` in `frontend/`. Open ones are listed in the README under "Still to do".

## 4. Reporting a problem

Please open an issue on GitHub that says you found a security problem, **without the details**, and ask for a private way to send them. This is a personal project, so there is no promised response time.
