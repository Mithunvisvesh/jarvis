# Threat model

What could go wrong with JARVIS, sorted by the STRIDE categories, and what is done about it. See also [SECURITY.md](./SECURITY.md).

## 1. What it covers

JARVIS runs on one computer for one person: a FastAPI back end, a React page, and JSON files. There are no user accounts.

1. A message goes from the page to `/api/chat/stream` or `/api/chat`.
2. Rules in `app/router.py` decide what it is about. A free-form request goes to the AI model, which may use a fixed list of tools.
3. Reminders, missions and memories are saved in `data/reminders.json`, `missions.json` and `facts.json`.
4. The steps of the last 50 requests are kept in `logs/traces.json`.

Outside the boundary: the AI providers (Cloudflare, Groq), and the browser's speech recognition.

## 2. Threats

### Spoofing
* **Threat**: A website open in the same browser, or another device, talks to the API as if it were Jarvis's page.
* **What is done**: `app/local_guard.py` refuses other origins and unknown host names. The start scripts and Docker Compose make the server reachable only from this computer.
* **What remains**: There is no login. Any program on the same computer can use the API.

### Tampering
* **Threat**: A message, a note or a saved text tricks the AI into changing or deleting data.
* **What is done**: Tools check every value and make at most 6 changes for each question. Deleting needs the user's click. Files are replaced in one step, a damaged file is set aside, and a backup is made before a wipe.
* **What remains**: The AI can add or change a reminder, mission or memory without a click. The reply shows what was changed.

### Repudiation
* **Threat**: Something was changed and nobody can tell why.
* **What is done**: `app/trace_store.py` records the message, the steps, the tools and the times of each request.
* **What remains**: Only the last 50 requests are kept, and the file can be edited or deleted.

### Information disclosure
* **Threat**: Private memories or messages reach others.
* **What is done**: Git ignores `data/`, `logs/` and `.env`, and the Docker image leaves them out. The briefing and, unless allowed, notes are kept out of everything sent to a model.
* **What remains**: AI answers need data from the user, so the provider sees it. An app that the user connects to the MCP server can read reminders and memories. The files on disk are not encrypted, and traces contain the messages.

### Denial of service
* **Threat**: Loops, long answers or many requests block the app or use up the free AI limits.
* **What is done**: Each question has limits: 8 model calls, 10 tool calls, 12,000 tokens and 60 seconds for the assistant, and 120 seconds in all. Each chat handles one message at a time. When a provider reports a limit, it is paused.
* **What remains**: There is no limit on the number of requests from this computer.

### Elevation of privilege
* **Threat**: The AI is tricked into running commands or programs.
* **What is done**: No tool runs commands. It can open only what the user put on a list (empty by default), and only after a click. The MCP server is a separate process with four tools that only read: `get_system_stats`, `get_memories`, `get_reminders` and `get_due_reminders`.
