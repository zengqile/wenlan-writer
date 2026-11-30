#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

echo "== WenLan / 文澜 =="

if [ ! -d ".venv" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv .venv
fi

echo "Installing backend dependencies..."
./.venv/bin/python -m pip install -q -r backend/requirements.txt

cd frontend
if [ ! -d "node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm install --no-audit --no-fund
fi
echo "Building frontend..."
npm run build
cd ..

export WENLAN_DATA_DIR="$ROOT/backend/data"
cd backend
echo ""
echo "Open http://127.0.0.1:8000"
echo "Press Ctrl+C to stop."
exec ../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
