# JARVIS — Deployment Guide

## 1. Local Workstation (Windows 11 PowerShell)

### Prerequisites
- Python 3.11+ (tested with Python 3.12.10) & `uv` (or `pip`)
- Node.js 20+ (tested with v24.22.0) & `npm`
- Ollama installed with a small quantized model (tested with `qwen2.5:3b`)

### Quick Start
```powershell
Copy-Item .env.example .env
# Optional: set JARVIS_ADMIN_PASSWORD in .env

# Launch backend & frontend
.\scripts\start-dev.ps1
```

Open `http://127.0.0.1:5173`. If you left `JARVIS_ADMIN_PASSWORD` blank, read `data\initial_admin_credentials.txt` to sign in as `admin`, change the password in Settings, and delete that file.

### Manual Backend Setup
```powershell
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

### Manual Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

### Optional Local Extras (Install Only If Needed)
- **Offline Whisper STT**: `uv pip install --python backend\.venv\Scripts\python.exe faster-whisper` (uses lazy loading + idle unload to preserve 8 GB RAM)
- **Playwright Chromium**: `uv pip install --python backend\.venv\Scripts\python.exe playwright` then `backend\.venv\Scripts\playwright.exe install chromium`
- **PyAutoGUI desktop control**: `uv pip install --python backend\.venv\Scripts\python.exe pyautogui` and set `JARVIS_ENABLE_DESKTOP_AUTOMATION=true`
- **PostgreSQL driver**: `uv pip install --python backend\.venv\Scripts\python.exe "psycopg[binary]"`
- **Piper local TTS**: Download the Piper Windows release binary + an `.onnx` voice model and set `JARVIS_PIPER_BIN` and `JARVIS_PIPER_MODEL_PATH` in `.env`.

## 2. Docker Compose Deployment

SQLite default:
```powershell
docker compose up --build
```

With PostgreSQL 16 profile:
```powershell
$env:POSTGRES_PASSWORD="use-a-strong-password"
$env:JARVIS_DATABASE_URL="postgresql+psycopg://jarvis:$env:POSTGRES_PASSWORD@postgres:5432/jarvis"
docker compose --profile postgres up --build
```

Open `http://localhost:3000`.
