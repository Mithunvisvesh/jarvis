# Kaggle Competition Submission: Project JARVIS

> **From July 2026.** This text describes the first release, which used Gemini. For what Jarvis does today, see the [README](./README.md).

## 1. Basic Details

* **Title**: JARVIS: An Event-Driven AI Operating Companion
* **Subtitle**: Context-aware developer companion built on Google ADK 2.0 and MCP stdio subprocesses for local memory and diagnostics management.

---

## 2. Project Links

* **GitHub Repository**: https://github.com/Mithunvisvesh/jarvis

---

## 3. Project Description

### A. Executive Summary: The AI Operating Companion
Traditional AI chatbot integrations operate reactively, sitting state-free in a browser tab processing isolated string prompts. Project **JARVIS** (Just A Rather Very Intelligent System) pioneers the transition to a proactive **AI Operating Companion**. 

True developer enablement does not result from linking an uncurated pool of dozens of API connectors. Rather, it emerges from **deep context synthesis**. JARVIS works alongside the operator, aware of high-level goals and agenda deadlines. Instead of requiring users to manually prompt multiple endpoints, JARVIS proactively aligns these workspace parameters—dynamically organizing developer tasks, emitting temporal alert chimes, and monitoring system workloads. By anchoring its cognitive loops in the developer's immediate context, JARVIS minimizes friction and protects the flow state.

### B. System Architecture & Google ADK 2.0
The backend core of JARVIS is engineered as a decoupled workflow graph using the **Google Agent Development Kit (ADK) 2.0**:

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
```

1. **OrchestratorNode**: Performs LLM intent classification (SYSTEM, REMINDER, MEMORY_STORE, MEMORY_RECALL, MISSION, CHAT) using a Gemini Flash model with a structured JSON output configuration. It implements a **Fast Path Bypass** for simple conversational messages, routing them directly to the frontend node to optimize latency.
2. **BackgroundDataNode**: Manages operations such as memory recall, semantic storage, reminder scheduling, and hardware stats gathering via the `BackgroundDataAgent`.
3. **UIFrontendNode**: Executed by the `UIFrontendAgent`, this node consumes raw background datasets and formats the final markdown response alongside the synchronized React client state.

All communications between sub-agents occur asynchronously over a central thread-safe Pydantic event bus, ensuring complete isolation of concerns.

### C. Model Context Protocol (MCP) Subprocess
To maintain process boundary safety, JARVIS runs local systems instrumentation via the standard **Model Context Protocol (MCP)**.
* Spawns the MCP server (`tools/mcp_server.py`) as an isolated python subprocess.
* Exchanges JSON-RPC 2.0 payloads strictly over standard input/output (`stdin`/`stdout`) streams.
* Restricts tools to verified local utilities (`get_system_stats`, `get_due_reminders`, `get_memories`), blocking arbitrary command-line execution or environment pollution.

### D. Core Capabilities & Context Engine
* **Dynamic Daily Briefing**: Upon startup, JARVIS queries local reminder and mission stores to compile a briefing without reading bloated logs. It calculates checklist completions and overdue items on the fly.
* **Real-Time Token Streaming**: Streams responses to client bubble dialogues using Server-Sent Events (SSE) `/api/chat/stream`. Sub-agents publish `PARTIAL_TEXT` events to the bus, which are flushed immediately to keep client waveforms responsive.
* **Episodic Memory Deduplication**: Fact storage utilizes a similarity-threshold filter (`>= 85%` SequenceMatcher ratio) to prevent cognitive database clutter. If a matching fact exists, it updates the timestamp and informs the user: *"I already have that noted."*

### E. Security, Resilience, & Production Readiness
We enforced strict software engineering constraints to ensure corporate and competition readiness:
* **Concurrent Database Safety**: Storage read/write queries to `reminders.json` and `facts.json` are serialized using reentrant locks (`threading.RLock()`) to block concurrent race conditions.
* **Container Privilege Separation**: The Docker container executes under a dedicated, non-privileged system user (`USER appuser` with UID 8888), securing process operations.
* **Prompt Injection Shielding**: A keyword filter refuses known override phrases, and several prompts wrap the user's text in triple quotes (`'''{prompt}'''`) to make instruction hijacking harder.
* **Automated Linting & Threat Modeling**: A pre-commit configuration for Semgrep and a STRIDE threat model help to find security problems early.

### F. JARVIS v3.0: The Future UI/UX Roadmap
While v2.0 focuses on backend graph resilience and a clean React MVP, v3.0 will transition the web client into an immersive, spatial HUD environment. Three visual panels will map developer cognitive states:

* **I. Episodic Memory Graph**: An interactive, force-directed network graph visualizing recorded facts as nodes and relationship paths.
* **II. Developer Diagnostics Panel**: A real-time telemetry dashboard monitoring CPU, RAM, and GPU workloads, alongside event bus latency timelines.
* **III. Missions Control Panel**: A Gantt-style milestone tracker integrating capstone deliverables, repository Git commit velocity, and upcoming deadlines.
