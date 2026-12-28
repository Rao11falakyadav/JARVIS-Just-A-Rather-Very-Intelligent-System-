# JARVIS — Just A Rather Very Intelligent System

A **local-first, autonomous, multimodal AI operating system** combining a personal AI assistant experience with FDE-grade enterprise agent engineering: LangGraph orchestration, structured Ollama planning, least-privilege RBAC, explicit human-approval checkpoints, FAISS RAG memory, interruptible voice interaction, real `psutil` monitoring, and modular integration connectors.

> Engineered for **8 GB RAM workstations** with zero paid API requirements and zero fake metrics or simulated tool successes.

## Exact Windows Setup (PowerShell)

```powershell
# 1. Configure environment (optional: set JARVIS_ADMIN_PASSWORD)
Copy-Item .env.example .env

# 2. Backend venv (Python 3.12 via uv)
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
cd ..

# 3. Frontend dependencies
cd frontend
npm install
cd ..

# 4. Run tests & production build check
.\scripts\verify.ps1

# 5. Start both backend (127.0.0.1:8000) and frontend (127.0.0.1:5173)
.\scripts\start-dev.ps1
```

Open **http://127.0.0.1:5173** in your browser.
- If `JARVIS_ADMIN_PASSWORD` is left blank in `.env`, a random bootstrap admin password is written once to `data\initial_admin_credentials.txt`. Sign in, rotate the password under **Settings**, and delete that file.

### Verify Ollama (`qwen2.5:3b`)
```powershell
ollama list
# If missing:
ollama pull qwen2.5:3b
```
Note: JARVIS defaults to `http://127.0.0.1:11434` (IPv4) rather than `localhost` to avoid Windows IPv6 lookup delays.

## Project Structure

```text
JARVIS/
├── backend/              # FastAPI, LangGraph, Ollama, SQLAlchemy, FAISS, Voice, Tools, Integrations
│   ├── app/              # Modular production source
│   ├── tests/            # Pytest unit, security, RAG, WS, RBAC, and approval integration tests
│   └── Dockerfile
├── frontend/             # React 18, TypeScript, Vite, Tailwind CSS, Lucide icons
│   ├── src/pages/        # All 8 working pages
│   └── Dockerfile
├── docs/                 # ARCHITECTURE.md, SECURITY.md, DEPLOYMENT.md, ROADMAP.md
├── scripts/              # start-dev.ps1, verify.ps1
├── workspace_sandbox/    # Default permitted directory for file tools
├── docker-compose.yml    # Backend + Frontend + optional PostgreSQL 16 profile
└── .env.example          # Environment-driven configuration template
```

## Key Capabilities

| Module | Implementation |
| --- | --- |
| **Core Brain** | Async Ollama client (`qwen2.5:3b`), single-model semaphore, Pydantic `ExecutionPlan` structured output |
| **Agent Engine** | Real LangGraph `StateGraph` implementing 10-stage pipeline with `PENDING / PLANNING / RUNNING / WAITING_FOR_APPROVAL / COMPLETED / FAILED` |
| **Computer Tools** | 12 permission-gated tools + MCP JSON-RPC 2.0 schema export (`get_system_info`, sandboxed file search/read/write/delete, allowlisted approval-gated terminal, doc extraction, RAG search, screenshot, authorized app launch, PyAutoGUI gated, SSRF-guarded browser) |
| **Long-Term Memory** | 5-tier SQLite (PostgreSQL-compatible) memory + real FAISS `IndexIDMap2(IndexFlatIP)` vector RAG + secret redactor + `<untrusted_document>` prompt-injection quarantine |
| **Voice** | Web Audio PCM WAV recording + real RMS VAD bar + backend WAV VAD endpoint + lazy `faster-whisper` & Piper adapters + interruptible browser Web Speech fallbacks |
| **Enterprise & Monitoring** | GitHub, Slack, Gmail, Calendar, REST allowlist, External SQL DB, MCP connectors with live health probes; real `psutil` sparklines, latency percentiles, audit logs, and deterministic agent evaluation suite |
| **Security** | `scrypt` password hashing, JWT REST & WS auth, RBAC (`viewer`, `operator`, `admin`), path sandboxing, command metacharacter blocking, SSRF guard, secret-redacting JSON logs |

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/SECURITY.md](docs/SECURITY.md)
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)
- [docs/ROADMAP.md](docs/ROADMAP.md)
