# Project JARVIS — Google AI Agents Intensive Capstone Competition Write-Up

## 1. Executive Summary: The AI Operating Companion

Traditional AI integrations often fall into the trap of the "reactive chatbot"—a stateless, passive dialogue box that sits in a browser tab waiting for prompt inputs, processing isolated strings without any awareness of the developer's environmental state. Project **JARVIS** (Just A Rather Very Intelligent System) is built on a fundamentally different paradigm: the **proactive AI Operating Companion**.

True workspace intelligence does not come from exposing an unstructured list of hundreds of API integrations. Rather, it emerges from **deep context synthesis**. JARVIS works alongside the operator, continuously aware of high-level goals, git branch status, active files, and daily deadlines. Instead of requiring the user to explicitly query multiple systems, JARVIS proactively aligns these dimensions, dynamically structuring developer focus, automating agenda notifications, and monitoring hardware resources. By anchoring reasoning in the developer's immediate context, JARVIS minimizes cognitive friction and protects the flow state.

---

## 2. System Architecture & Google ADK 2.0

JARVIS implements a decoupled, event-driven Agent-to-Agent (A2A) mesh orchestrating specialized nodes over a central asynchronous message bus. 

### Decoupled Workflow Graph
The backend agent is constructed as a structured directed acyclic graph (DAG) using the **Google Agent Development Kit (ADK) 2.0**:

```
                  ┌──────────────────┐
                  │   User Prompt    │
                  └──────────────────┘
                           │
                           ▼
               ┌───────────────────────┐
               │   OrchestratorNode    │ (LLM Intent Classification)
               └───────────────────────┘
                 /                   \
        (Fast Path Bypass)    (Requires Telemetry/Memory/Agendas)
               /                       \
              ▼                         ▼
   ┌───────────────────┐      ┌───────────────────────┐
   │                   │      │  BackgroundDataNode   │
   │                   │      └───────────────────────┘
   │                   │                 │
   │  UIFrontendNode   │ ◄───────────────┘
   │                   │
   │ (Synthesizes raw  │
   │  response + state │
   │  row data payload)│
   └───────────────────┘
                           │
                           ▼
                ┌─────────────────────┐
                │ SSE / Token Stream  │ (Real-time Markdown + React State)
                └─────────────────────┘
```

1. **OrchestratorNode**: Performs light LLM intent classification (SYSTEM, REMINDER, MEMORY_STORE, MEMORY_RECALL, MISSION, CHAT) with a deterministic fallback classifier. It gates workflow execution by implementing a **Fast Path Bypass** for simple conversational messages, routing them directly to the frontend node to save latency and token costs.
2. **BackgroundDataNode**: Manages operations such as memory recall, semantic storage, reminder scheduling, and hardware stats gathering via the `BackgroundDataAgent`.
3. **UIFrontendNode**: Executed by the `UIFrontendAgent`, this node consumes raw background datasets, maps them against system instructions, and formats the final markdown response alongside the synchronized React client state.

### Model Context Protocol (MCP) Integration
To execute system actions safely, JARVIS avoids arbitrary in-process scripts. Instead, it implements a native **Model Context Protocol (MCP)** client/server architecture. 
* The server (`tools/mcp_server.py`) runs as an isolated subprocess.
* Communication occurs over standard input/output (`stdin`/`stdout`) streams utilizing the JSON-RPC 2.0 protocol.
* Exposed tools (`get_system_stats`, `get_due_reminders`, `get_memories`) are strongly bound to local JSON database models, ensuring strict process boundary isolation and resource safety.

---

## 3. Core Capabilities & Context Engine

### Dynamic Daily Briefing
Upon startup or welcome initialization, JARVIS queries local reminders and active missions to synthesize a unified daily briefing. Unlike reactive architectures that parse heavy log archives (`history.log`), JARVIS relies on a state-based **Context Engine** that calculates overdue reminders, maps active developer branch timelines, and highlights immediate priorities (e.g. *completing the portfolio capstone*) dynamically.

### Real-Time Token Streaming
To support highly responsive visual animations (like the glowing voice waveform sigil), JARVIS pipes model outputs token-by-token.
* The backend establishes a Server-Sent Events (SSE) stream endpoint `/api/chat/stream`.
* Sub-agents publish token fragments to the event bus (`PARTIAL_TEXT` events).
* The SSE handler yields these fragments in real-time, matching them with unique stream keys in React to prevent rendering stutters.

### Semantic Memory Deduplication
To prevent database bloating and cognitive noise, facts stored in the episodic memory database pass through a verification filter:
* A `SequenceMatcher`-based similarity threshold (`>= 85%`) blocks duplicate entries.
* If a duplicate is detected, the event bus updates the fact's timestamp and returns a cached warning: *"I already have that noted."*

---

## 4. Security, Resilience, & Production Readiness

We applied rigorous engineering constraints to ensure the companion is robust, secure, and production-ready:

* **Concurrent Database Safety**: To secure localized JSON storage files against concurrent reads/writes (e.g. background agents polling stats while user requests schedule a reminder), all file operations are wrapped in reentrant locks (`threading.RLock()`).
* **Container Privilege Separation**: The Uvicorn and FastAPI application container environment does not execute under root privileges. The Docker configuration sets up a dedicated, non-privileged user (`USER appuser` with UID 8888) and assigns directory ownership accordingly.
* **Prompt Injection Shielding**: Every downstream LLM interaction (classification fallbacks and semantic memory synthesizers) encloses user inputs within triple quote delimiters (`'''{prompt}'''`) to block structural hijacking attempts.
* **Automated Threat Modeling**: Static checks are managed via pre-commit Git hooks enforcing Semgrep policies, vulnerability dependency scanning, and ruff styling rules.

---

## 5. JARVIS v3.0: The Future UI/UX Roadmap

While the v2.0 milestone successfully hardened backend ADK graph routing and established a clean, responsive React MVP, the future **JARVIS v3.0** release will transition from a flat dashboard into an immersive, spatial HUD environment. 

This UI upgrade will visually map developer cognitive states across three major panels:

### I. The Episodic Memory Semantic Graph
Rather than listing facts as text, memory blocks will render as an interactive, force-directed node graph. Users will be able to hover over nodes to inspect recorded facts, trace relationship paths, and manually break outdated semantic links.
[INSERT AI CONCEPT IMAGE HERE]

### II. Developer Diagnostics Observability Panel
A live telemetry monitor displaying CPU, RAM, and GPU workloads, overlaying real-time event bus latency timelines and MCP subprocess JSON-RPC packet rates.
[INSERT AI CONCEPT IMAGE HERE]

### III. Missions Control Panel
A Gantt-style milestone tracker illustrating capstone deliverables, repository git commit velocity, and upcoming academic deadlines sorted by immediate priority.
[INSERT AI CONCEPT IMAGE HERE]
