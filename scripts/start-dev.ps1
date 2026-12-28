# Launch JARVIS backend and frontend in separate Windows PowerShell windows.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "Created .env from .env.example" -ForegroundColor Cyan
}

Write-Host "Starting JARVIS Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000"

Start-Sleep -Seconds 2

Write-Host "Starting JARVIS Frontend (http://127.0.0.1:5173)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; npm run dev"

Write-Host "JARVIS launched. Open http://127.0.0.1:5173" -ForegroundColor Green
Write-Host "If JARVIS_ADMIN_PASSWORD is blank in .env, check data\initial_admin_credentials.txt for the bootstrap password." -ForegroundColor Yellow
