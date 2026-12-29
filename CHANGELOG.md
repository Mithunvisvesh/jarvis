# Changelog

All notable changes to the **JARVIS** capstone project will be documented in this file.

---

## [Unreleased]

### Added
- **Free AI models with a fallback**: `gpt-oss-120b` on Cloudflare Workers AI, then on Groq. Only a fixed list of free models is accepted, and every answer shows which one gave it.
- **An assistant that uses tools**: changes reminders, ticks off mission tasks, and finds and saves memories from free-form requests. Deleting needs a click on a card.
- **Daily briefing**, **notes search** (read-only, off by default), **desktop alerts**, **opening things from an approved list** (off by default, a click every time), **hands-free voice** and a stop button for speech.
- **Snooze, dismiss and edit** for reminders.
- **A complete MCP server**: other apps can connect and read reminders, memories and system readings. It supports the current protocol version and the earlier ones.
- `open_jarvis.bat` for a desktop shortcut on Windows: starts Jarvis if needed and opens the page.
- `tools/live_check.py` checks the AI keys with a few small calls.
- Front-end tests, and back-end tests that need no key and no network.

### Changed
- Reminders understand dates and weekdays, become overdue, and are ticked off for one turn at a time.
- New Session clears only the chat. Wiping data is in Settings, asks first and leaves a backup.
- Simple requests are recognized by rules, without an AI call. The rules save only what is clearly worded; the rest goes to the AI.
- `cloudbuild.yaml` no longer deploys open to everyone.
- `SECURITY.md` and `THREAT_MODEL.md` are rewritten to match the code, including what is not protected.
- The API answers only Jarvis's own pages on this computer.
- Docker publishes its ports only to this computer, and `.env` is no longer copied into the image.
- The start scripts install the front-end packages. Node.js 20.19+ or 22.12+ is needed.

### Removed
- **Gemini and Vertex AI**, including the automatic switch to Vertex AI when a Google Cloud login was found.
- Invented system readings, and the GitHub, Notion and Google Calendar switches that did nothing.

### Fixed
- The GPU load is read again, on Windows also for Intel and AMD. The old package read only NVIDIA cards and didn't work with Python 3.12.
- Damaged data files were overwritten with empty ones.
- Reminders from the Agenda form never alerted.
- A message could be handled twice when the connection was cut.
- "Program" was read as a question about RAM.

### Still open
- See "Still to do" in the [README](./README.md#still-to-do).

---

## [0.1.0] - 2026-07-02

### Added
- **Demo Mode Seeding**: Instroduced `/api/demo/load` endpoint and frontend loader dashboard to instantly seed facts, missions, and reminders.
- **Native TTS Speech Synthesis**: Added browser-native speech synthesis with voice package caching and local storage toggles.
- **Interactive Integrations Matrix**: Upgraded the settings matrix to support active state toggles (GitHub, Notion, Google Calendar) caching to local storage and emitting events.
- **Academic Citation**: Added `/CITATION.cff` for project referencing.
- **Frontend Env Template**: Created `frontend/.env.example` defining standard base URL parameters.

### Changed
- **Honest Integrations Labels**: Refined connected states to honestly display `ENABLED (PLANNED)` / `UNAVAILABLE` and revised logging text to prevent misleading judges.
- **Description Update**: Defined the project metadata description inside `pyproject.toml`.
- **walkthrough.md documentation**: Synced implementation logs with final release notes.

### Removed
- **Unpolished Planning Doc**: Deleted the temporary file `AI Agent Capstone Project Blueprint.docx` from the workspace root.
- **Placeholder JSON**: Removed the empty `deployment_metadata.json` metadata record.
