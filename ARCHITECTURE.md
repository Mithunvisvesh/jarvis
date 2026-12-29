# JARVIS architecture

The app is in `jarvis/`: a FastAPI back end, a React page in `frontend/`, and JSON files in `data/`. Everything runs on one computer.

## 1. The path of a message

The page sends each message with its own ID to `/api/chat/stream` (or `/api/chat`, which waits for the whole answer). Both use the same code in `app/chat_service.py`: the same ID is handled once, so asking again after a cut connection repeats the answer and not the action.

The message then goes through an ADK 2.0 workflow (`app/agent.py`):

```mermaid
sequenceDiagram
    actor User
    participant O as orchestrator
    participant A as assistant_node
    participant B as background_data_node
    participant U as ui_frontend_node

    User->>O: message
    Note over O: app/router.py finds the intent by rules, no AI
    alt free-form request and an AI model is ready
        O->>A: model with a fixed list of tools
        A->>U: answer and what was done
        opt the model could not be reached and nothing was done
            A->>B: the rules take over
        end
    else simple request
        O->>B: read or save
        B->>U: result
    else small talk
        O->>U: fixed reply
    end
    U->>User: reply, word by word
```

The steps run in one process. They report progress as typed events on an in-memory bus (`app/event_bus.py`), which the server passes on to the page and stores as a trace in `logs/traces.json`.

## 2. AI models (`app/ai_provider.py`)

- This is the only file that calls a model. It accepts a fixed list of free models and tries them in order.
- When a model reports a limit, a refused key or a fault, it is paused and the next one is used. A blank answer counts as a fault.
- Google's Vertex AI, which can be billed, is switched off when the app loads.

## 3. The assistant and its tools (`app/assistant.py`, `app/assistant_tools.py`)

- The model gets the date and time, the short profile in `app/config.py`, the memories that match the question, the last few messages and the tool list. It can look up, add and change reminders, add missions and tick off tasks, look up and save memories, and read system stats.
- Tools check every value. A wrong call changes nothing, and the model is told why.
- Limits for each question: 8 model calls, 10 tool calls, 6 changes, 12,000 tokens and 60 seconds.
- The same change is made once per message, also when another model takes over midway.
- If the model fails after a change, Jarvis confirms the change itself.
- Deleting only creates a card. The deletion happens in `/api/confirm/{id}`, after the user's click. Opening something from the user's list (`app/launcher.py`) works the same way.

## 4. Data

- `data/facts.json`, `missions.json` and `reminders.json` are written through `app/storage.py`: a new file replaces the old one in one step, a damaged file is set aside instead of overwritten, and a backup is made before a wipe or a demo load.
- `app/reminder_time.py` works out when a reminder is due. A daily or weekly reminder is ticked off for one turn at a time.
- `app/notes.py` reads the chosen notes folders and never writes to them.
- Replies marked `local_only` (the briefing and notes) are left out of the history that goes to a model. Both the page and the server check this.

## 5. MCP

`tools/mcp_server.py` is a hand-written Model Context Protocol server that runs as a separate process, over standard input and output. It offers four tools that only read: `get_system_stats`, `get_memories`, `get_reminders` and `get_due_reminders`. Resources, prompts and subscriptions are not offered.

- It speaks version `2026-07-28`, where every request stands alone, and the earlier versions from `2024-11-05` to `2025-11-25`, which start with `initialize`.
- Jarvis itself starts it for system stats, with one request of the current version. Its other data is read directly.
- `/api/mcp` gives the same tools over HTTP, for programs on this computer.
- It was checked with the official Python and JavaScript clients, which use the earlier versions, and against the official schemas of `2025-11-25` and `2026-07-28`.

## 6. Safety

- `app/local_guard.py` refuses requests from other websites and for unknown host names. There is no login, so the server must stay on this computer.
- A keyword check refuses obvious attempts to override the instructions. The real protection is the short tool list and the click before a deletion.
- System readings that can't be measured are shown as "n/a".
