"""Validate and load owner-confirmed persona specs into the personas table (used by C2/C3 runs).

Usage:
    python scripts/load_personas.py --file dashboards/dashboard_b_course/personas.json [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from _boot import boot  # noqa: E402


def load_personas(path: Path, *, dry_run: bool = False):
    from app.schemas.persona import PersonaSpec

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("persona file must contain a JSON list")
    specs = [PersonaSpec.model_validate(item) for item in raw]
    unconfirmed = [f"{s.role}/{s.literacy}" for s in specs if not s.confirmed_by_owner]
    if unconfirmed:  # the runner does not check this, so refuse here
        raise ValueError(f"personas not confirmed by the owner: {', '.join(unconfirmed)}")
    if not dry_run:
        from app.api.routes.personas import create_persona
        from app.database.connection import session_scope
        with session_scope() as session:
            specs = [create_persona(s, db=session) for s in specs]
    return specs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, required=True, help="persona JSON file")
    parser.add_argument("--dry-run", action="store_true", help="validate only; do not write to the database")
    args = parser.parse_args(argv)

    boot()
    specs = load_personas(args.file, dry_run=args.dry_run)
    print(f"{'validated (dry run)' if args.dry_run else 'upserted'}: {len(specs)} personas from {args.file}")
    for s in specs:
        print(f"  {s.persona_id or '-'}: {s.dashboard}/{s.role} literacy={s.literacy} digital_skill={s.digital_skill}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
