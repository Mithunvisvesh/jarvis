# JARVIS — Event-Driven AI Operating Companion

JARVIS (Just A Rather Very Intelligent System) is a context-aware, offline-first AI operating companion designed to keep developers in their flow state. Engineered with the **Google Agent Development Kit (ADK) 2.0** and the **Model Context Protocol (MCP)**, it manages episodic memory deduplication, goal-oriented project roadmaps, and scheduling agendas, hiding complex multi-agent event choreographies behind a cinematic, responsive developer interface.

---

## 🏗️ System Architecture

JARVIS implements a decoupled, event-driven Agent-to-Agent (A2A) mesh and standard Model Context Protocol (MCP) subprocesses:

```mermaid
graph TD
    %% Styling
    classDef React fill:#050810,stroke:#00D4FF,stroke-width:2px,color:#fff;
    classDef FastAPI fill:#050810,stroke:#00FF9F,stroke-width:2px,color:#fff;
    classDef Storage fill:#050810,stroke:#FF6B35,stroke-width:2px,color:#fff;
    classDef Subprocess fill:#050810,stroke:#FF0080,stroke-width:2px,color:#fff;
    
    %% Nodes
    A["React Client (Vite App)"]:::React
    B["FastAPI Web Server (server.py)"]:::FastAPI
    C["OrchestratorNode"]:::FastAPI
    D["BackgroundDataNode (BackgroundDataAgent)"]:::FastAPI
    E["UIFrontendNode (UIFrontendAgent)"]:::FastAPI
    F["Event Bus (global_event_bus)"]:::FastAPI
    G["MCP Server Subprocess (mcp_server.py)"]:::Subprocess
    H["Data Storage (facts.json / missions.json / reminders.json)"]:::Storage

    %% Connections
    A -->|POST /api/chat/stream| B
    B -->|Initialize app| C
    C -->|Classify & Route| F
    F -->|Telemetry/Memories/Agendas| D
    F -->|Direct Bypass Fast Path| E
    D -->|Fetch & Mutate| G
    D -->|Publish result| F
    F -->|Synthesize response| E
    E -->|Stream SSE token response| A
    G -->|Read/Write| H
```

### Core Architecture Highlights
1. **ADK 2.0 Graph Routing**: A three-node execution flow (`Orchestrator` $\rightarrow$ `BackgroundData` $\rightarrow$ `UIFrontend`) implemented via `@node` components. An LLM-based intent classifier selectively routes execution, featuring a **Fast Path Bypass** for direct conversational queries to optimize latency and token count.
2. **Decoupled A2A Event Bus**: Asynchronous communication between the `BackgroundDataAgent` (tool polling, database updates) and the `UIFrontendAgent` (response synthesis) over a strongly-typed, thread-safe Pydantic event bus.
3. **Subprocessed MCP Interface**: Exposes local system telemetry and database tools using an isolated JSON-RPC 2.0 stdio subprocess bridge, securing the main backend process.

---

## 🖼️ User Interface Preview

JARVIS features a cinematic glassmorphism user interface designed for operator focus.

#### 💬 1. Personalized Greeting & Chat Interface
![Personalized Greeting & Chat View](./jarvis/docs/images/dashboard_chat.png)

#### 🎯 2. Missions Checklist Tracker
![Missions Tracker View](./jarvis/docs/images/dashboard_missions.png)

#### ⚡ 3. Developer Mode Diagnostics Panel
![Developer Mode Panel](./jarvis/docs/images/developer_mode.png)

---

## 📊 Capability Status Matrix

| Capability | Status | Notes |
|---|---|---|
| **ADK 2.0 GraphAgent** | ✅ | Three-node workflow (`Orchestrator` $\rightarrow$ `BackgroundData` $\rightarrow$ `UIFrontend`) using `@node` routing. |
| **Token Streaming** | ✅ | Server-Sent Events (SSE) pipe partial tokens live into UI message bubbles. |
| **A2A Event Bus** | ✅ | Decoupled asynchronous event contracts mapped with typed Pydantic event payloads. |
| **MCP stdio Transport** | ✅ | Spawns `mcp_server.py` as an isolated subprocess executing JSON-RPC 2.0 queries over `stdin`/`stdout`. |
| **Memory & Deduplication** | ✅ | Fact storage utilizing a `>= 85%` similarity verification threshold (`difflib.SequenceMatcher`). |
| **Mission System** | ✅ | Goal-to-task deconstruction using Operator Context (`CORE_USER_CONTEXT`) to output specific, context-aware milestones. |
| **Voice Input** | ✅ | Browser-native Web Speech API push-to-talk with pulsing sigil animations. |
| **Agenda & Scheduling** | ✅ | CRUD support for daily, weekly, or one-time reminders sorted by urgency tiers. |
| **Session Persistence** | ✅ | Short-term context hydrated from client `localStorage`. |
| **Observability Tracing** | ✅ | Developer diagnostics detailing latency timelines, event logs, and confidence rates. |
| **Production Build** | ✅ | Optimized asset packages compiled through Vite dev engines. |
| **Security Controls** | ✅ | Semgrep static analysis checks, STRIDE threat models, and query injection validation. |

---

## 🚀 Quick Start (Clean Machine)

Follow these steps to launch JARVIS locally. All project files, configuration scripts, and python environments are nested inside the inner `/jarvis/` subdirectory.

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Environment Setup
1. Clone the repository and navigate to the project directory:
   ```bash
   git clone https://github.com/Mithunvisvesh/jarvis.git
   cd jarvis/jarvis
   ```
2. Create and activate a Python virtual environment:
   ```bash
   # Install uv if not already installed (pip install uv)
   uv venv
   # Windows:
   .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   uv sync
   ```
4. Copy the environment template and set your Gemini API key:
   ```bash
   cp .env.example .env
   # Edit .env and enter your GEMINI_API_KEY
   ```

### 2. Running the Application
#### Windows (Single Command)
Run the batch script to launch the backend server and start the frontend client:
```cmd
start_jarvis.bat
```

#### macOS/Linux (Single Command)
Execute the startup shell script:
```bash
chmod +x start_jarvis.sh
./start_jarvis.sh
```

---

## 🛠️ Developer Diagnostics

Toggle **DEVELOPER MODE** under the `SYSTEM` tab in the sidebar to review:
- Latency statistics per agent node.
- Live event bus execution timelines.
- Raw JSON state payloads.
- MCP subprocess connection states.

---

## 🤖 AI Agentic Development Guide

For details on the agentic development lifecycle, evaluation loops, local playgrounds, and pre-deployment workflows designed for AI coding assistants, refer to the **[GEMINI.md](./jarvis/GEMINI.md)** specification document.
