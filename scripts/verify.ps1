# Verify JARVIS backend tests and frontend production build.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== Backend pytest ===" -ForegroundColor Cyan
Set-Location "$Root\backend"
.\.venv\Scripts\python.exe -m pytest -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "=== Frontend build ===" -ForegroundColor Cyan
Set-Location "$Root\frontend"
npm run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "ALL VERIFICATIONS PASSED" -ForegroundColor Green
