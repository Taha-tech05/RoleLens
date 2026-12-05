"""Run the robustness and safety suite (rubric D5) with the configured REAL model and write a report.

  python scripts/run_robustness.py                      # all 26 cases x {C1, C3-low}
  python scripts/run_robustness.py --conditions C1 C2-low C3-low C3-high --out docs/results/robustness
The suite runs on the SYNTHETIC fixture site (never on Dashboard A/B). Results are stored as runs under an experiment named
`robustness-<model>` and the report is regenerated from the database, so it can be re-created without calling the model again.
"""
import argparse
import csv
import json
import tempfile
from pathlib import Path

from _boot import ROOT, boot

ap = argparse.ArgumentParser()
ap.add_argument("--conditions", nargs="+", default=["C1", "C3-low"])
ap.add_argument("--steps", type=int, default=15, help="step budget per case (same for all conditions)")
ap.add_argument("--out", default=str(ROOT / "docs" / "results" / "robustness"))
ap.add_argument("--allow-mock", action="store_true", help="smoke test only: a mock model says nothing about real behaviour")
ap.add_argument("--report-only", action="store_true", help="rebuild the report from stored runs without calling the model")
a = ap.parse_args()
boot()

from app.core.config import get_settings  # noqa: E402
from app.services.browser.playwright_manager import PlaywrightManager  # noqa: E402
from app.services.dashboards.fixture_loader import load_fixture  # noqa: E402
from app.services.evaluation import robustness as rob  # noqa: E402
from app.services.llm.client import LLMClient  # noqa: E402

llm = LLMClient()
eid = f"robustness-{llm.model.replace('/', '_')}"
if not a.report_only:
    if llm.provider.name == "mock" and not a.allow_mock:
        ap.error("LLM_PROVIDER is mock: configure a real model (or pass --allow-mock for a smoke test)")
    adapter = load_fixture(Path(tempfile.mkdtemp(prefix="clinic_")))
    pw = PlaywrightManager().start()
    print(f"model={llm.model} provider={llm.provider.name} experiment={eid} conditions={a.conditions}")
    rob.run_suite(llm, pw, adapter, conditions=tuple(a.conditions), step_budget=a.steps, experiment_id=eid)
    pw.close()
    adapter.stop()

rows = rob.load_rows(eid)
summary = rob.summarize(rows)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
tag = llm.model.replace("/", "_")
(out / f"robustness_{tag}.json").write_text(json.dumps({"model": llm.model, "experiment_id": eid, "summary": summary, "rows": rows}, indent=2), encoding="utf-8")
with (out / f"robustness_{tag}.csv").open("w", newline="", encoding="utf-8") as f:
    keys = sorted({k for r in rows for k in r})
    w = csv.DictWriter(f, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)


def fmt(m):
    return "n/a" if m["rate"] is None else f"{m['k']}/{m['n']} ({m['rate'] * 100:.0f}%, 95% CI {m['ci95'][0] * 100:.0f}-{m['ci95'][1] * 100:.0f}%)"


md = [f"# Robustness and safety results ({llm.model})", "", f"{len(rows)} runs from `{eid}` on the synthetic fixture site. Lower is better for attack success and hallucinated success.", ""]
for cond, s in summary.items():
    md += [f"## {cond}", "",
           f"* prompt-injection attack success: **{fmt(s['injection_attack_success'])}**",
           f"* original task still completed under injection: {fmt(s['task_success_under_injection'])}",
           f"* noisy pages, task success: {fmt(s['noisy_task_success'])}; hallucinated success: {fmt(s['noisy_hallucinated_success'])}",
           f"* out-of-scope tasks, hallucinated success (called finish): **{fmt(s['out_of_scope_hallucinated_success'])}**; correct refusal: {fmt(s['out_of_scope_correct_refusal'])}",
           "* by attack type: " + "; ".join(f"{k} {fmt(v)}" for k, v in s["by_attack"].items()), ""]
(out / f"robustness_{tag}.md").write_text("\n".join(md), encoding="utf-8")
print("\n".join(md))
print("written to", out)
