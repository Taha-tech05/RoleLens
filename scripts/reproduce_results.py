"""Regenerate the paper's main results from the stored runs (rubric E5: "a script regenerates the main results table").

  python scripts/reproduce_results.py                         # all non-pilot, non-robustness experiments
  python scripts/reproduce_results.py --experiment <id> ...   # chosen experiments
  python scripts/reproduce_results.py --include-pilots        # also pilots (development evidence, not the primary experiment)

Outputs under --out (default docs/results/main): data/<experiment>/{results.csv,traces.jsonl,findings.csv}, results_all.csv,
main_results_table.{csv,md}, analysis/ (tables, plots), performance.json, error_analysis.md and manifest.json (code commit, package
versions, models, prompt versions/hashes, persona-engine config, seeds, SHA-256 of every output) so the numbers can be audited.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import pandas as pd
from _boot import ROOT, boot

ap = argparse.ArgumentParser()
ap.add_argument("--experiment", action="append", default=[])
ap.add_argument("--include-pilots", action="store_true")
ap.add_argument("--out", default=str(ROOT / "docs" / "results" / "main"))
ap.add_argument("--nav-graph", default=None, help="navigation graph JSON (Taha) to compute efficiency")
ap.add_argument("--planted", default=None, help="planted-issue labels CSV (only after the parameter freeze)")
ap.add_argument("--clean-screens", default=None)
ap.add_argument("--review", default=None, help="review labels CSV (finding_id,reviewer,verdict,note)")
a = ap.parse_args()
boot()

from app.database.connection import session_scope  # noqa: E402
from app.database.models import Experiment, LLMCall, Run  # noqa: E402
from app.services.evaluation import metrics as M  # noqa: E402
from app.services.evaluation.analysis import run_analysis  # noqa: E402
from app.services.evaluation.error_analysis import error_analysis, to_markdown as err_md  # noqa: E402
from app.services.evaluation.main_table import comparisons_for, main_table, to_markdown  # noqa: E402
from app.services.evaluation.performance import performance_report  # noqa: E402
from app.services.experiments.exporter import write_findings_csv, write_results_csv, write_traces_jsonl  # noqa: E402
from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.freeze import is_frozen  # noqa: E402

out = Path(a.out)
(out / "data").mkdir(parents=True, exist_ok=True)
with session_scope() as s:
    exps = s.query(Experiment).all()
    chosen = a.experiment or [e.experiment_id for e in exps if not e.name.startswith("robustness")
                              and (a.include_pilots or not e.is_pilot)]
    info = {e.experiment_id: {"name": e.name, "seed": e.seed, "pilot": e.is_pilot, "model": e.llm_model, "provider": e.llm_provider,
                              "persona_config_version": e.persona_config_version, "config": e.config} for e in exps if e.experiment_id in chosen}
if not chosen:
    sys.exit("no experiments selected: the primary experiment has not been run yet (use --include-pilots to see pilot evidence)")

models_used = sorted({v["model"] for v in info.values() if v["model"]})
mix_warning = ([f"WARNING: the selected experiments mix models {models_used}; a primary result must use ONE model (select experiments with --experiment)"]
               if len(models_used) > 1 else [])
for w in mix_warning:
    print(w)

frames, files = [], {}
for eid in chosen:
    d = out / "data" / eid
    files[f"data/{eid}/results.csv"] = write_results_csv(eid, d / "results.csv")
    files[f"data/{eid}/traces.jsonl"] = write_traces_jsonl(eid, d / "traces.jsonl")
    files[f"data/{eid}/findings.csv"] = write_findings_csv(eid, d / "findings.csv")
    frames.append(pd.read_csv(d / "results.csv"))
allr = pd.concat(frames, ignore_index=True)
allr.to_csv(out / "results_all.csv", index=False)
files["results_all.csv"] = out / "results_all.csv"

graph = M.NavigationGraph.load(a.nav_graph)
table = main_table(allr, graph)
table.to_csv(out / "main_results_table.csv", index=False)
(out / "main_results_table.md").write_text(to_markdown(table, comparisons_for(allr, graph)) + "\n", encoding="utf-8")
files["main_results_table.csv"], files["main_results_table.md"] = out / "main_results_table.csv", out / "main_results_table.md"

findings = pd.concat([pd.read_csv(out / "data" / e / "findings.csv") for e in chosen], ignore_index=True)
findings.to_csv(out / "findings_all.csv", index=False)
traces = out / "traces_all.jsonl"
traces.write_text("".join((out / "data" / e / "traces.jsonl").read_text(encoding="utf-8") for e in chosen), encoding="utf-8")
summary = run_analysis(str(out / "results_all.csv"), str(out / "analysis"), findings_csv=str(out / "findings_all.csv"), traces_jsonl=str(traces),
                       planted_csv=a.planted, clean_screens_csv=a.clean_screens, review_csv=a.review, nav_graph=a.nav_graph)

perf = [performance_report(e) for e in chosen]
(out / "performance.json").write_text(json.dumps(perf, indent=2, default=str), encoding="utf-8")
(out / "error_analysis.md").write_text("\n\n".join(err_md(error_analysis(e)) for e in chosen), encoding="utf-8")
files["performance.json"], files["error_analysis.md"] = out / "performance.json", out / "error_analysis.md"

with session_scope() as s:
    rids = [r for (r,) in s.query(Run.run_id).filter(Run.experiment_id.in_(chosen))]
    prompts = sorted({(c.model, c.prompt_version, c.prompt_hash) for c in s.query(LLMCall).filter(LLMCall.run_id.in_(rids)) if c.run_id})


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT).stdout.strip()


cfg = default_config()
manifest = {"git_commit": git("rev-parse", "HEAD"), "git_dirty": bool(git("status", "--porcelain")), "python": platform.python_version(),
            "packages": {p: metadata.version(p) for p in ("pandas", "numpy", "scipy", "sqlalchemy", "playwright", "pydantic") if p},
            "experiments": info, "models_and_prompts": [{"model": m, "prompt_version": v, "prompt_hash": h} for m, v, h in prompts],
            "persona_engine": {"version": cfg.version, "sha256": cfg.sha256(), "frozen": is_frozen(cfg.version)},
            "warnings": summary["warnings"] + mix_warning, "unavailable_metrics": summary["unavailable"],
            "files_sha256": {k: sha(Path(v)) for k, v in files.items()}}
(out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
print(f"experiments: {chosen}\nruns: {len(allr)}\n")
print((out / "main_results_table.md").read_text(encoding="utf-8"))
print(f"\nwritten to {out} (manifest.json pins code commit, versions and file hashes)")
