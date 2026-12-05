"""Human evaluation workflow (rubric D6).

  python scripts/human_eval.py make-sheets --n 40 [--extra teammates_outputs.json] --out docs/results/human_eval
  (give rater_a.csv to one person and rater_b.csv to another; keep KEY_do_not_share.json private)
  python scripts/human_eval.py agreement --a rater_a.csv --b rater_b.csv [--key KEY_do_not_share.json]
"""
import argparse
import json

from _boot import ROOT, boot

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
m = sub.add_parser("make-sheets")
m.add_argument("--n", type=int, default=40)
m.add_argument("--extra", action="append", default=[], help="JSON list of outputs from teammates' components")
m.add_argument("--out", default=str(ROOT / "docs" / "results" / "human_eval"))
g = sub.add_parser("agreement")
g.add_argument("--a", required=True)
g.add_argument("--b", required=True)
g.add_argument("--key", default=None, help="key file: also checks an LLM judge against the human consensus")
a = ap.parse_args()
boot()
from app.services.evaluation import human_eval as H  # noqa: E402

if a.cmd == "make-sheets":
    items = H.sample_agent_reports(a.n)
    for p in a.extra:
        items += H.load_extra(p)
    print(H.make_sheets(items, a.out), "->", a.out)
else:
    res = {"agreement": H.agreement(a.a, a.b)}
    if a.key:
        res["judge_vs_human_consensus"] = H.judge_vs_humans(a.key, a.a, a.b)
    print(json.dumps(res, indent=2))
