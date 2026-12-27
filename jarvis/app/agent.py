# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import asyncio
import os

from google.adk.apps import App
from google.adk.workflow import Workflow, START, Edge, node
from google.adk import Event
from google.genai import types
from google.adk.utils.content_utils import extract_text_from_content

from app.a2a_agents import AssistantAgent, BackgroundDataAgent, OrchestratorAgent, UIFrontendAgent
from app.ai_provider import is_available
from app.assistant import needs_ai

# Never use Vertex AI: it can be billed. This also overrides a "True" in .env,
# and a Google Cloud login on this computer is ignored.
for _switch in ("GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GENAI_USE_ENTERPRISE"):
    os.environ[_switch] = "False"
os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "default-project")

# The nodes are the only path a message takes. The agents do blocking work, so each
# one runs in a worker thread and the server stays responsive.


def _ids(ctx) -> tuple:
    session_id = getattr(getattr(ctx, "session", None), "id", "default")
    return ctx.state.get("workflow_id") or f"wf-{session_id}", ctx.state.get("request_id") or "req-default"


@node(name="orchestrator")
async def orchestrator_node(ctx, node_input) -> Event:
    """Decides what the message is about."""
    text = extract_text_from_content(node_input) if isinstance(node_input, types.Content) else str(node_input)
    intent = await asyncio.to_thread(OrchestratorAgent().run, *_ids(ctx), text)
    ctx.state["route"] = intent
    ctx.state["prompt"] = text
    use_ai = needs_ai(intent, text) and is_available()
    return Event(route="ASSISTANT" if use_ai else intent, output=text)


@node(name="assistant_node")
async def assistant_node(ctx, node_input) -> Event:
    """Lets the AI model answer. If it did nothing at all, the rules take over."""
    prompt = ctx.state.get("prompt") or str(node_input)
    result = await asyncio.to_thread(
        AssistantAgent().run, *_ids(ctx), prompt, ctx.state.get("recent_messages") or [], ctx.state.get("message_id"))
    if result is None:
        return Event(route=ctx.state.get("route", "CHAT"), output=prompt)
    ctx.state["outcome"] = "ASSISTANT"
    ctx.state["raw_data"] = result
    return Event(route="ASSISTANT", output=prompt)


# What each intent leaves in the session state: (key, done flag)
_STATE_KEYS = {
    "MEMORY_STORE": ("stored_fact", "memoryStored"),
    "MEMORY_RECALL": ("recalled_fact", "memoryRecalled"),
    "REMINDER": ("created_reminder", "reminderCreated"),
    "MISSION": ("created_mission", "missionCreated"),
}


@node(name="background_data_node")
async def background_data_node(ctx, node_input) -> str:
    """Handles tool polling and memory/reminder updates in the background."""
    route = ctx.state.get("route", "CHAT")
    prompt = ctx.state.get("prompt") or str(node_input)
    result = await asyncio.to_thread(
        BackgroundDataAgent().handle_intent, *_ids(ctx), route, prompt, ctx.state.get("message_id"))

    raw_data = result["raw_data"]
    ctx.state["outcome"] = result["intent"]
    ctx.state["raw_data"] = raw_data
    if route == "SYSTEM" and "stats" in raw_data:
        for key in ("cpuLoad", "ramLoad", "diskLoad", "gpuLoad"):
            ctx.state[key] = raw_data["stats"].get(key)
        ctx.state["telemetryGathered"] = True
    elif route in _STATE_KEYS and _STATE_KEYS[route][0] in raw_data:
        key, flag = _STATE_KEYS[route]
        ctx.state[key] = raw_data[key]
        ctx.state[flag] = True
    return "Background processing complete."


@node(name="ui_frontend_node")
async def ui_frontend_node(ctx, node_input) -> str:
    """Formats the final UI React state payload (role of UI_Frontend_Agent)."""
    payload = await asyncio.to_thread(
        UIFrontendAgent().handle_data,
        *_ids(ctx),
        ctx.state.get("outcome") or ctx.state.get("route", "CHAT"),
        ctx.state.get("prompt") or str(node_input),
        ctx.state.get("raw_data") or {},
    )
    payload["route"] = ctx.state.get("route", "CHAT")
    ctx.state["payload"] = payload
    return payload["message"]


_RULE_ROUTES = ["SYSTEM", "REMINDER", "AGENDA", "BRIEFING", "NOTES", "OPEN", "MEMORY_STORE", "MEMORY_RECALL", "MISSION"]

jarvis_core_workflow = Workflow(
    name="jarvis_core_workflow",
    edges=[
        Edge(from_node=START, to_node=orchestrator_node),
        Edge(from_node=orchestrator_node, to_node=assistant_node, route="ASSISTANT"),
        Edge(from_node=orchestrator_node, to_node=background_data_node, route=_RULE_ROUTES),
        Edge(from_node=orchestrator_node, to_node=ui_frontend_node, route="CHAT"),
        Edge(from_node=assistant_node, to_node=background_data_node, route=_RULE_ROUTES),
        Edge(from_node=assistant_node, to_node=ui_frontend_node, route=["CHAT", "ASSISTANT"]),
        Edge(from_node=background_data_node, to_node=ui_frontend_node)
    ]
)

workflow_app = App(
    root_agent=jarvis_core_workflow,
    name="workflow_app"
)

# Map app to workflow_app to preserve import compatibility in server.py
app = workflow_app
