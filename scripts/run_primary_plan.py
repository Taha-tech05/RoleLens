"""Run the pre-registered plan (docs/experiment_plan.md): stage 1 model comparison, rule-based model choice, stage 2 primary experiment.

  python scripts/run_primary_plan.py                       # stage 1 for the 3 candidates, choose, then stage 2 with the winner
  python scripts/run_primary_plan.py --stage1-only
  python scripts/run_primary_plan.py --model <id> --stage2-only
Requirements: Dashboard B running at the URL in backend/config/dashboards.json, tasks + personas loaded, frozen persona config `primary-v1`,
a valid LLM key. Everything is resumable: rerun the same command after an interruption and finished runs are not repeated.
"""
import argparse
import os
import sys

from _boot import boot

DEFAULT_MODELS = ["deepseek/deepseek-v4.1-flash-1017", "google/gemini-2.5-flash-lite", "openai/gpt-oss-20b"]
ap = argparse.ArgumentParser()
ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
ap.add_argument("--model", default=None, help="skip stage 1 and use this model for stage 2")
ap.add_argument("--stage1-only", action="store_true")
ap.add_argument("--stage2-only", action="store_true")
ap.add_argument("--dashboards", nargs="+", default=["dashboard_b"])
ap.add_argument("--reps", type=int, default=3)
ap.add_argument("--config", default="primary-v1")
ap.add_argument("--prefix", default="primary", help="experiment name prefix; use another one (e.g. planted) to keep a run out of the paper tables")
a = ap.parse_args()
boot()

from app.core.config import reset_settings_cache  # noqa: E402
from app.database.connection import session_scope  # noqa: E402
from app.database.models import Run  # noqa: E402
from app.services.browser.playwright_manager import PlaywrightManager  # noqa: E402
from app.services.evaluation.performance import performance_report  # noqa: E402
from app.services.experiments import scheduler  # noqa: E402
from app.services.experiments.matrix_builder import build_real_matrix  # noqa: E402
from app.services.experiments.runner import ExperimentRunner  # noqa: E402
from app.services.llm.client import LLMClient  # noqa: E402


def slug(model: str) -> str:
    return model.replace("/", "-").replace(".", "")


def run_experiment(model: str, name: str, seed: int, reps: int) -> str:
    os.environ["LLM_MODEL"] = model
    os.environ["LLM_MODEL_VERSION"] = model                       # exact id is the pinned version
    reset_settings_cache()
    llm = LLMClient()
    cfg = build_real_matrix(a.dashboards, seed=seed, name=name, repetitions=reps, tasks_per_role=5, persona_config_version=a.config)
    eid = scheduler.create_experiment(cfg, llm_provider=llm.provider.name, llm_model=llm.model)
    runner = ExperimentRunner(PlaywrightManager().start(), llm, persona_config_version=a.config)   # refuses a non-frozen config
    print(f"[{model}] experiment {eid}")
    print(runner.run(eid))
    runner.reset_manager.close()
    runner.pw.close()
    return eid


def choose(stats: dict[str, dict]) -> tuple[str, str]:
    """The rule written in docs/experiment_plan.md (uses no C2-vs-C3 information)."""
    ok = {m: s for m, s in stats.items() if (s["first_reply_valid_rate"] or 0) >= 0.85} or stats
    best = max(ok, key=lambda m: (ok[m]["c1_success"] or 0, ok[m]["overall_success"] or 0, -(ok[m]["cost_per_run"] or 1e9)))
    return best, "; ".join(f"{m}: C1 {s['c1_success']:.2f}, all {s['overall_success']:.2f}, first-reply valid {s['first_reply_valid_rate']:.2f}, "
                           f"cost/run ${s['cost_per_run'] or 0:.5f}" for m, s in stats.items())


winner = a.model
if not a.stage2_only and not a.model:
    stats = {}
    for m in a.models:
        eid = run_experiment(m, f"cmp-{slug(m)}", 1, 1)
        perf = performance_report(eid)
        with session_scope() as s:
            runs = s.query(Run).filter(Run.experiment_id == eid, Run.status == "completed").all()
        c1 = [bool(r.success) for r in runs if r.condition == "C1"]
        stats[m] = {"c1_success": sum(c1) / len(c1) if c1 else None, "overall_success": sum(bool(r.success) for r in runs) / max(len(runs), 1),
                    "first_reply_valid_rate": perf["overall"]["first_reply_valid_rate"],
                    "cost_per_run": perf["by_config"] and sum(g["cost_per_run_usd"] or 0 for g in perf["by_config"].values()) / len(perf["by_config"])}
    winner, why = choose(stats)
    print("\nSTAGE 1 RESULT\n" + why + f"\nselected model: {winner}")
if a.stage1_only:
    sys.exit(0)
if not winner:
    sys.exit("no model selected: run stage 1 or pass --model")
run_experiment(winner, f"{a.prefix}-{slug(winner)}", 2026, a.reps)
print(f"\nstage 2 finished with {winner}; regenerate the tables with: python scripts/reproduce_results.py --experiment <id>")
