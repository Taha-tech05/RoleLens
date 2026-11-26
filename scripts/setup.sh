#!/usr/bin/env bash
# One-shot local setup (no Docker needed: SQLite + mock LLM). Run from the repo root.
set -euo pipefail
python -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
pip install -r backend/requirements.txt
python -m playwright install chromium
[ -f .env ] || cp .env.example .env
(cd backend && python -m alembic upgrade head)
python scripts/seed_db.py
echo "Setup complete. Try: (cd backend && python -m pytest -q)   or   python scripts/persona_engine_demo.py"
