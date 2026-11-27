"""Shared bootstrap for scripts: put backend/ on sys.path, optionally point at a DB, ensure the dev schema."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def boot(database_url: str | None = None):
    from app.database import connection
    if database_url:
        connection.configure(database_url)
    connection.ensure_schema()
    return ROOT
