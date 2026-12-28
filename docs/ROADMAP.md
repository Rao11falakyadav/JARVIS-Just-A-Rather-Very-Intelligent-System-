# JARVIS — Completed Features & Extension Roadmap

## Completed (v0.1.0)
- **Phase 1 — Environment & Architecture**: Inspected Windows 11 host (7.73 GB RAM, Intel i5-1235U, Ollama 0.40.26 with `qwen2.5:3b`, Python 3.12, Node 24, Docker 29). Designed modular monolith with clean adapter interfaces.
- **Phase 2 — FastAPI Backend & Ollama**: Async `OllamaClient` (`127.0.0.1:11434`, single-model semaphore, structured JSON mode, latency telemetry, honest offline status).
- **Phase 3 & 4 — React Command Center & WebSockets**: 8-page dark-first UI (Dashboard, Chat & Voice, Agent Workspace, Task History, Memory Manager, Integrations, System Monitor, Settings) connected via JWT REST + authenticated reconnecting WebSocket (`/ws`).
- **Phase 5 — LangGraph Autonomous Engine**: 10-stage `StateGraph` pipeline (`intent -> context -> plan -> tool_selection -> permission_check -> execute -> validate -> memory_update -> final_report`) with human-approval pause/resume and honest `deterministic_fallback` mode when Ollama is offline.
- **Phase 6 — Controlled Tool Execution**: 12 real tools (`get_system_info`, `search_files`, `read_file`, `write_file`, `delete_file`, `run_command`, `extract_document`, `search_knowledge`, `take_screenshot`, `open_authorized_app`, `desktop_action`, `browser_navigate`) + MCP JSON-RPC 2.0 client & schema export.
- **Phase 7 — Memory & FAISS RAG**: 5-tier SQLite/PostgreSQL-compatible memory, sensitive-data guard, PDF/TXT/MD/CSV/JSON chunking, real FAISS `IndexIDMap2(IndexFlatIP)` vector store with zero-extra-RAM hashed TF-IDF embeddings, and `<untrusted_document>` prompt-injection quarantine.
- **Phase 8 — Voice Intelligence**: Client Web Audio PCM WAV recording + real RMS energy VAD meter + backend WAV VAD parser + lazy-load `faster-whisper` adapter + Piper CLI adapter + interruptible browser Web Speech API / SpeechSynthesis fallbacks.
- **Phase 9 — Enterprise Integrations & Monitoring**: Modular connector registry (GitHub, Gmail, Google Calendar, Slack, REST API allowlist, External SQL DB, MCP Server) with live health checks, real `psutil` SVG sparklines, latency percentiles, tool statistics, audit logs, and deterministic agent evaluation suite.
- **Phase 10 — Tests & Docs**: Automated pytest suite, TypeScript + Vite production build, Docker Compose, PowerShell scripts, and architecture/security/deployment docs.

## Pending / Clean Extension Points
- **Offline `faster-whisper` & Piper installation**: Code adapters are implemented and probed live; binaries/voice weights are not pre-installed on this host.
- **Playwright Chromium browser binary**: Tool adapter uses Playwright automatically when installed, otherwise falls back transparently to SSRF-guarded HTTP fetch.
- **Gmail / Google Calendar OAuth token refresh flow**: Connector adapters report `unconfigured` honestly until `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REFRESH_TOKEN` are supplied.
- **PostgreSQL Alembic migrations**: Schema is PostgreSQL-compatible via SQLAlchemy 2.0 `create_all`; add Alembic revisions before multi-version customer upgrades.
- **Persistent LangGraph checkpointer**: Approval pause states persist reconstructed step state in SQLite across restarts; upgrading to `langgraph-checkpoint-sqlite` or Postgres checkpointer enables full graph snapshot resume.
- **Multi-turn tool-chaining variables**: Support passing structured output fields from step `N` directly into step `N+1` arguments (e.g., `search_files` → `read_file`).
- **SSO / OIDC enterprise auth**: Add OIDC provider adapter alongside local scrypt + JWT auth for corporate deployments.
