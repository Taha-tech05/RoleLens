"""Idempotent start-up loading of owner-authored tasks and owner-confirmed personas (used by docker compose).

  python -m app.database.bootstrap --tasks /srv/b/tasks.json --personas /srv/b/personas.json

Missing files are skipped (so the stack starts with an empty database); invalid files fail loudly. Personas that are not
confirmed_by_owner are refused, exactly like scripts/load_personas.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.api.routes.personas import create_persona
from app.api.routes.tasks import upsert_task
from app.database.connection import session_scope
from app.schemas.persona import PersonaSpec
from app.services.tasks.validation import validate_task


def load_tasks(path: Path) -> int:
    raw = json.loads(path.read_text(encoding="utf-8"))
    tasks = [validate_task({**t, "dashboard": str(t["dashboard"]).replace("-", "_")}) for t in raw]
    with session_scope() as s:
        for t in tasks:
            upsert_task(s, t)
    return len(tasks)


def load_personas(path: Path) -> int:
    specs = [PersonaSpec.model_validate(p) for p in json.loads(path.read_text(encoding="utf-8"))]
    bad = [f"{p.role}/{p.literacy}" for p in specs if not p.confirmed_by_owner]
    if bad:
        raise ValueError(f"personas not confirmed by the owner: {', '.join(bad)}")
    with session_scope() as s:
        for p in specs:
            create_persona(p, db=s)
    return len(specs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tasks", action="append", default=[], type=Path)
    ap.add_argument("--personas", action="append", default=[], type=Path)
    a = ap.parse_args(argv)
    for p in a.tasks:
        print(f"tasks    {p}: " + (f"{load_tasks(p)} loaded" if p.exists() else "not found, skipped"))
    for p in a.personas:
        print(f"personas {p}: " + (f"{load_personas(p)} loaded" if p.exists() else "not found, skipped"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
