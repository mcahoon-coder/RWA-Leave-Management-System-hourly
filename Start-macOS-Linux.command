#!/bin/bash
set -e
cd "$(dirname "$0")"
if [ ! -d "venv" ]; then
  echo "[1/3] Creating virtual environment..."
  python3 -m venv venv
fi
echo "[2/3] Activating virtual environment..."
source venv/bin/activate
echo "[3/3] Installing dependencies (first run may take a minute)..."
python -m pip install --upgrade pip >/dev/null 2>&1 || true
pip install -r requirements.txt
if [ ! -f ".env" ]; then
  cp .env.example .env
fi
echo "Opening http://127.0.0.1:5000"
python - <<'PY'
import webbrowser; webbrowser.open("http://127.0.0.1:5000")
PY
echo "Starting the app..."
python app.py
