"""Run the statistics pipeline on exported CSV files (A8). Every reported number comes from these files."""
import argparse

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--results", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--findings")
ap.add_argument("--traces")
ap.add_argument("--planted", help="planted-issue labels CSV (ONLY after the parameter freeze)")
ap.add_argument("--clean-screens")
ap.add_argument("--review", help="review labels CSV (finding_id,reviewer,verdict,note)")
ap.add_argument("--nav-graph")
a = ap.parse_args()
boot()
from app.services.evaluation.analysis import run_analysis  # noqa: E402

s = run_analysis(a.results, a.out, findings_csv=a.findings, traces_jsonl=a.traces, planted_csv=a.planted,
                 clean_screens_csv=a.clean_screens, review_csv=a.review, nav_graph=a.nav_graph)
print("runs:", s["n_runs"])
for w in s["warnings"]:
    print("WARNING:", w)
for k, v in s["unavailable"].items():
    print(f"unavailable: {k}: {v}")
print("tables:", *s["tables"])
print("plots :", *s["plots"])
