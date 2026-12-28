# JARVIS — Architecture Documentation

## System Overview

JARVIS is a modular, local-first autonomous AI operating system designed around Forward Deployed Engineering (FDE) principles: environment-driven configuration, least-privilege permissions, honest observability, and clean swappable adapters.

```mermaid
flowchart LR
    UI["React + TS Dashboard\n(8 Pages, Web Audio VAD)"] -- "REST + JWT" --> API["FastAPI Backend"]
    UI -- "WS ?token=JWT" --> BUS["EventBus\n(Real-Time Stream)"]
    API --> AUTH["Auth & RBAC\n(scrypt + JWT)"]
    API --> AGENT["LangGraph StateGraph\n(10-Stage Pipeline)"]
    AGENT --> OLLAMA["Ollama Client\n(Semaphore=1, qwen2.5:3b)"]
    AGENT --> MEM["5-Tier Memory + FAISS RAG\n(tf-idf / ollama embeddings)"]
    AGENT --> TOOLS["ToolRegistry\n(12 Controlled Tools + MCP)"]
    AGENT --> DB["SQLAlchemy 2.0\n(SQLite / PostgreSQL)"]
    API --> INT["Modular Connectors\n(GitHub, Slack, Gmail, Calendar, REST, SQL, MCP)"]
    API --> VOICE["Voice Layer\n(WAV VAD, faster-whisper, Piper)"]
    API --> MON["Monitoring\n(psutil + telemetry + audit)"]
```

## 10-Stage Autonomous Execution Pipeline

Implemented in `backend/app/agent/graph.py` using LangGraph `StateGraph`:

1. `intent_understanding` — Initial intent classification and routing.
2. `context_retrieval` — Assembles short-term messages, preferences, project memory, execution history, and FAISS RAG document chunks (quarantined in `<untrusted_document>` tags).
3. `task_planning` — Requests a strict Pydantic `ExecutionPlan` from Ollama (`format=json_schema`). If Ollama is unreachable, explicitly switches to `planner_mode="deterministic_fallback"` (never fakes LLM output).
4. `tool_selection` — Verifies planned tools exist in `ToolRegistry` and neutralizes unknown names.
5. `permission_check` — Enforces RBAC (`viewer < operator < admin`), allowlists, and `requires_approval`. Pauses cleanly in `WAITING_FOR_APPROVAL` and writes a persistent `ApprovalRequest`.
6. `execute_step` — Runs the real tool with bounded retries and logs `ToolExecutionLog` + `AuditLog`.
7. `validate_result` — Checks `validation_passed`; failures never report as `COMPLETED`.
8. `memory_update` — Persists redacted execution summary (when enabled and free of credentials).
9. `final_report` — Generates a report strictly grounded in verified step results.
10. **Human Approval Resume** — When an admin approves or rejects via `POST /api/tasks/approvals/{id}/decide`, execution resumes at the exact step index (or skips and records `outcome_kind="skipped"`).

## Database Portability

All ORM models in `backend/app/db/models.py` use standard SQLAlchemy 2.0 types (`Integer`, `String`, `Text`, `JSON`, `Float`, `Boolean`, `DateTime(timezone=True)`), allowing seamless deployment against **SQLite** (local workstation default) or **PostgreSQL 16** (`JARVIS_DATABASE_URL=postgresql+psycopg://...`).

## Low-Memory (8 GB RAM) Strategy

- **Single-model concurrency lock**: `asyncio.Semaphore(JARVIS_OLLAMA_MAX_CONCURRENT)` guarantees Ollama never loads competing models simultaneously.
- **Zero-extra-RAM default RAG**: `tfidf_faiss` uses signed feature hashing (512-dim float32, L2-normalized) stored in a real **FAISS `IndexIDMap2(IndexFlatIP)`** persisted to disk. Optional Ollama neural embeddings remain configurable via `JARVIS_EMBEDDING_PROVIDER=ollama`.
- **Lazy STT model loading**: Optional `faster-whisper` loads only on audio requests and auto-unloads after `JARVIS_WHISPER_IDLE_UNLOAD_SECONDS`.
- **Modest context window**: `JARVIS_OLLAMA_NUM_CTX=2048` and `keep_alive=30s` by default. Set `JARVIS_OLLAMA_KEEP_ALIVE` higher on machines with spare RAM.
- Ollama requests share a bounded async HTTP connection pool and remain serialized by the existing model semaphore. Responses stream internally so time-to-first-token is measured from the first actual content chunk.
- Monitoring records process and system usage from `psutil`, task/tool outcomes from persisted database rows, and LLM latency/token totals from real Ollama response metadata. Counters are process lifetime totals; no synthetic values are inserted.
- React page modules load on navigation. Backend monitoring database aggregation runs in a worker thread so it does not block the async event loop.
- **IPv4 Ollama default**: Uses `http://127.0.0.1:11434` to avoid Windows IPv6 `localhost` lookup delays.

## Performance Verification

Run `scripts/verify.ps1` to execute the full backend suite and frontend production build. `backend/tests/test_performance.py` checks connection-pool reuse, streamed output handling, and measured token/latency counters with a deterministic in-process HTTP transport; it does not claim model throughput.

For machine-level before/after comparisons, run the same representative task set on the same machine and model, with Ollama warmed once, and record the System Monitor metrics before and after each run. Compare task latency, measured prompt/output tokens, backend RSS, system RAM, tool success, and completion rate. Do not compare cold-start and warm-model runs as if they were equivalent. Live Ollama is required for meaningful inference latency or concurrency benchmarks.
