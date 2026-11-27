"""Write a blank independent annotation sheet for the T5 persona-spec set."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from _boot import ROOT

SHOW_COLS = ["form_id", "field", "prompt_view"]
ANNOTATOR = "ali"
DEFAULT_DATASET = ROOT / "eval" / "datasets" / "persona_spec" / "persona_spec_set_v0.1.0-synthetic.json"
DEFAULT_OUT = ROOT / "eval" / "datasets" / "persona_spec" / "ali_annotation_sheet.csv"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    from app.services.evaluation.labels import annotation_template, load_dataset

    ds = load_dataset(args.dataset)
    if ds.dataset != "persona_spec":
        raise ValueError("annotation sheet requires a persona_spec dataset")
    annotation_template(ds.items, args.out, SHOW_COLS, ANNOTATOR)
    print(f"blank sheet written (no labels included): {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
