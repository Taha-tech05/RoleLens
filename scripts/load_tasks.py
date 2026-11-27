"""Validate and load owner-authored tasks (T2 T3) into the tasks table.

Usage:
    python scripts/load_tasks.py --dry-run
    python scripts/load_tasks.py --file data/planted_issues/dashboard_a/tasks.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from _boot import ROOT, boot  # noqa: E402

DEFAULT_FILE = ROOT / "data" / "planted_issues" / "dashboard_a" / "tasks.json"


def normalize_dashboard_name(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("task dashboard must be a non-empty string")
    return value.strip().replace("-", "_")


def load_tasks(path: Path, *, dashboard_name: str | None = None, dry_run: bool = False):
    """Validate every task in the JSON file; upsert them unless dry_run is set."""
    from app.services.tasks.validation import validate_task

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("task file must contain a JSON list")

    tasks = []
    for index, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"task #{index} must be a JSON object")
        data = dict(item)
        data["dashboard"] = dashboard_name or normalize_dashboard_name(data.get("dashboard"))
        try:
            tasks.append(validate_task(data))
        except ValueError as exc:
            raise ValueError(f"invalid task #{index} ({data.get('task_id', '?')}): {exc}") from exc

    if not dry_run:
        from app.api.routes.tasks import upsert_task
        from app.database.connection import session_scope
        with session_scope() as session:
            for task in tasks:
                upsert_task(session, task)

    return tasks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="task JSON file")
    parser.add_argument("--dry-run", action="store_true", help="validate only; do not write to the database")
    parser.add_argument("--dashboard-name", help="override the dashboard name for every task")
    args = parser.parse_args(argv)

    boot()
    tasks = load_tasks(args.file, dashboard_name=args.dashboard_name, dry_run=args.dry_run)
    action = "validated (dry run, no tasks written)" if args.dry_run else "upserted"
    print(f"{action}: {len(tasks)} tasks from {args.file}")
    for task in tasks:
        print(f"  {task.task_id}: {task.dashboard}/{task.role} {task.expected_outcome.type} "
              f"{task.expected_outcome.value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
