"""Annotation workflow helper (A7): blank sheet for an independent annotator, kappa, disagreements, resolution.

  python scripts/annotate.py template --dataset eval/datasets/ux_critique/<file>.json --annotator ali --out sheet.csv
  python scripts/annotate.py kappa --first first.csv --second second.csv [--out report.json]
  python scripts/annotate.py resolve --first first.csv --second second.csv --resolutions res.csv --out final.csv
CSV columns: item_id,label (extra columns ignored). Compute kappa BEFORE discussing disagreements.
"""
import argparse
import csv
import json
from pathlib import Path

from _boot import boot

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
t = sub.add_parser("template")
t.add_argument("--dataset", required=True)
t.add_argument("--annotator", required=True)
t.add_argument("--out", required=True)
k = sub.add_parser("kappa")
k.add_argument("--first", required=True)
k.add_argument("--second", required=True)
k.add_argument("--out")
r = sub.add_parser("resolve")
r.add_argument("--first", required=True)
r.add_argument("--second", required=True)
r.add_argument("--resolutions", required=True)
r.add_argument("--out", required=True)
a = ap.parse_args()
boot()
from app.services.evaluation import labels as L  # noqa: E402

if a.cmd == "template":
    ds = L.load_dataset(a.dataset)
    cols = ["task_description", "expected_outcome", "final_state_evidence"] if ds.dataset == "judge" else ["screenshot_path", "visible_page_info"]
    L.annotation_template(ds.items, a.out, cols, a.annotator)      # label/ground-truth columns are NOT copied
    print("blank sheet written (no labels included):", a.out)
elif a.cmd == "kappa":
    res = L.compare_annotations(L.read_annotation_csv(a.first), L.read_annotation_csv(a.second))
    print(json.dumps({x: res[x] for x in ("n", "agreement", "kappa", "disagreements")}, indent=2))
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=2), encoding="utf-8")
else:
    first, second = L.read_annotation_csv(a.first), L.read_annotation_csv(a.second)
    final = L.resolve(first, second, L.read_annotation_csv(a.resolutions))
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "final_label"])
        w.writerows(sorted(final.items()))
    print("final labels:", len(final), "->", a.out)
