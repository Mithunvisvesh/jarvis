# JARVIS: a personal AI companion

JARVIS runs on your own computer. It keeps your reminders, missions and memories, shows how the computer is doing, briefs you once a day and answers questions with a free AI model. It is built with the **Google Agent Development Kit (ADK) 2.0**, FastAPI and React.

It works without any AI key: then it follows simple requests by rules. With a free key it also understands free-form requests and uses its own tools to carry them out.

> **Status: it works, and it is still being developed.** What is missing or untested is under [Still to do](#still-to-do).

---

## What it can do

| Feature | Without AI | With AI |
|---|---|---|
| **Reminders** (once, daily, weekly) | "Remind me tomorrow at 5 PM to call home". Edit, finish and delete them in the Agenda; snooze or dismiss an alert | Also "move my gym reminder to 7 and tick off the first task" |
| **Missions** | "Help me finish my capstone" saves a mission with general steps | The steps fit the goal |
| **Memory** | "Remember that my exam is on Monday", "What do you remember about my exam?" | Matching memories are used in every AI answer |
| **Daily briefing** | On the first open each day, or on "brief me": what is overdue, today's reminders, the next step in each mission, recent memories | Same; it never uses AI |
| **Notes search** | "Search my notes for deadlock" in the folders you choose. Read-only `.md` and `.txt`; off by default | Can answer from your notes, only if you allow it |
| **System readings** | Real CPU, RAM and disk; GPU and temperature where the computer reports them, otherwise "n/a" | Can explain them |
| **Opening things** | "Open my notes folder", for what you put on the list. A click every time; off by default | Same, in your own words |
| **Alerts** | On the page, and as a desktop notification if you turn it on. Jarvis must be open in a tab | Same |
| **Voice** | Speak a message, hands-free mode, answers read aloud with a stop button. Chrome sends microphone sound to Google to turn it into text | Same |
| **Questions and conversation** | Says that no model is set up | Answers |

Every answer shows which model gave it, or "Answered without AI".

### What it will not do
- **Delete on its own.** When you ask the AI to delete something, a card appears and nothing happens until you click Delete.
- **Act on its own outside Jarvis.** It can open only the apps, files and websites you put on a list, and asks for a click every time. It can't change files or send messages.
- **Use a paid model.** Only the models in the list below are accepted. When the free limits are used up, it says so, and everything that needs no AI goes on working.

---

## Quick start

You need Python 3.11 to 3.13, [uv](https://docs.astral.sh/uv/) and Node.js 20.19+ or 22.12+.

```bash
git clone https://github.com/Mithunvisvesh/jarvis.git
cd jarvis/jarvis
```

Then start it. The first start installs the packages.

- **Windows:** `start_jarvis.bat`. For one click, make a desktop shortcut to `open_jarvis.bat`: it starts Jarvis if needed and opens the page
- **macOS and Linux:** `./start_jarvis.sh`

Open **http://localhost:4173**.

### Turn on AI (optional, free)

Copy `.env.example` to `.env`, fill in one or both of these, and restart Jarvis:

| Order | Model | Settings | Where to get them |
|---|---|---|---|
| 1 | `gpt-oss-120b` on Cloudflare Workers AI | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | [Workers AI, Use REST API](https://developers.cloudflare.com/workers-ai/get-started/rest-api/) |
| 2 | `gpt-oss-120b` on Groq | `GROQ_API_KEY` | [Groq console](https://console.groq.com/docs/quickstart) |
| Off by default | `qwen2.5:3b` with Ollama, on this computer | `JARVIS_AI_MODELS` | See `.env.example` |

**Stay on the free plans.** Jarvis can't see your plan: a paid Cloudflare plan or an upgraded Groq account can be billed for the same calls.

Check the keys with a few small calls:
```bash
uv run python -m tools.live_check
```

### Use it from another app (optional)

Jarvis has an MCP server, so apps that support the [Model Context Protocol](https://modelcontextprotocol.io) can read your reminders, memories and system readings. It has no tools that change something, and Jarvis doesn't have to be running. In the settings of the other app, add this with your own path:

```json
{
  "mcpServers": {
    "jarvis": {
      "command": "uv",
      "args": ["run", "--directory", "C:/path/to/jarvis/jarvis", "python", "-m", "tools.mcp_server"]
    }
  }
}
```

**What the other app reads may go to its own AI.** Connect only apps you trust with your memories.

### Other settings
All are explained in [`.env.example`](./jarvis/.env.example), including the notes folders.

---

## Your data

- Everything is stored in `jarvis/data/` and `jarvis/logs/` on your computer.
- **For an answer that uses AI**, the provider gets your message, the short profile in `jarvis/app/config.py` (name, studies, goal), the last few chat messages, and the memories, reminders, missions or readings the answer needs. Settings shows which model is in use.
- **Never sent:** the daily briefing, and notes passages unless `JARVIS_NOTES_TO_CLOUD` is `true`. They are also left out of the chat history that goes with later questions.
- The API has no login. It accepts requests only from Jarvis's own pages on this computer. **Don't put it on the internet.**
- A backup is made in `jarvis/data/` before a wipe or before loading the demo data. Delete old backups yourself if you don't want them.

---

## How it works

```mermaid
graph TD
    A["React page"] -->|POST /api/chat/stream| B["FastAPI (server.py)"]
    B --> C["orchestrator: finds the intent by rules"]
    C -->|free-form request, AI ready| D["assistant: AI model with tools"]
    C -->|simple request| E["background: reads and saves"]
    C -->|small talk| F["ui_frontend: builds the reply"]
    D -->|answered| F
    D -->|no AI after all| E
    E --> F
    F -->|events, word by word| A
    D & E --> H["JSON files in data/"]
    D & E -->|system readings| G["MCP server, a separate process"]
```

More in [ARCHITECTURE.md](./ARCHITECTURE.md).

---

## Screenshots

From the first release in July 2026. The current pages have the same look, but some panels have changed.

![Chat](./jarvis/docs/images/dashboard_chat.png)
![Missions](./jarvis/docs/images/dashboard_missions.png)
![Developer mode](./jarvis/docs/images/developer_mode.png)

---

## Still to do

**Not tested yet**
- A real microphone, spoken answers and desktop notifications (only stand-ins so far)
- The Docker build
- Longer everyday use. Unusual wordings can still be misread, so check what Jarvis says it saved

**To improve**
- Bring the profile in `jarvis/app/config.py` up to date. It is from July 2026
- Update the front-end packages: `npm audit` lists 13 known problems
- New screenshots

**Planned**
- Calendar and email: reading first, then drafts, and nothing sent without a click

---

## Development

Run these in `jarvis/`:

```bash
uv sync
npm ci --prefix frontend
uv run uvicorn server:app --port 8001     # back end
npm run dev --prefix frontend             # page at http://localhost:5173

uv run pytest tests/unit tests/integration
uv run python run_evals.py
npm run lint --prefix frontend
npm test --prefix frontend
```

The tests use no key and no network, and they don't touch `data/`.

**Developer mode** (in the SYSTEM page) shows the steps, timings and events of each request.

For AI coding assistants, see [GEMINI.md](./jarvis/GEMINI.md).
