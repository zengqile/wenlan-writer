$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "== WenLan / 文澜 ==" -ForegroundColor Green

if (-not (Test-Path ".venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv .venv
}

Write-Host "Installing backend dependencies..."
& .\.venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt

Push-Location frontend
if (-not (Test-Path "node_modules")) {
    Write-Host "Installing frontend dependencies..."
    npm install --no-audit --no-fund
}
Write-Host "Building frontend..."
npm run build
Pop-Location

$env:WENLAN_DATA_DIR = Join-Path $Root "backend\data"
Set-Location backend
Write-Host ""
Write-Host "Open http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop."
& ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
