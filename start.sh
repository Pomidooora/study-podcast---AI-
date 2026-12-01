#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -r requirements.txt
fi
printf 'Open http://127.0.0.1:8765 in your browser. Press Ctrl+C to stop.\n'
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
