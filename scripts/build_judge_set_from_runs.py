"""Build the REAL judge evaluation set from stored agent runs (rubric D1; replaces the synthetic stand-in).

Each item is one completed run on a real dashboard. Ground truth = the code-based END-STATE check stored with the run (URL, text or
database query), never the agent's own claim. `agent_claim` records what the agent said (finish / give up) so a judge can be tested
against over-claiming. The set is held out from prompt writing: it is derived from finished runs, not from anything the judge prompt saw.

  python scripts/build_judge_set_from_runs.py [--experiment ID ...] [--include-pilots]
"""
import argparse
from pathlib import Path

from _boot import ROOT, boot

ap = argparse.ArgumentParser()
ap.add_argument("--experiment", action="append", default=[])
ap.add_argument("--include-pilots", action="store_true")
ap.add_argument("--version", default="1.0.0-real")
ap.add_argument("--out", default=str(ROOT / "eval" / "datasets" / "judge"))
a = ap.parse_args()
boot()

from app.database.connection import session_scope  # noqa: E402
from app.database.models import Experiment, Run, Task  # noqa: E402
from app.services.evaluation.labels import DatasetFile, save_dataset, validate_dataset  # noqa: E402

CLAIM = {"finish": "agent said the task was complete", "give_up": "agent gave up", "forced_give_up": "agent was forced to give up (patience budget)",
         "step_budget": "agent ran out of steps without finishing", "invalid_output": "agent stopped after invalid output", "token_budget": "token budget reached"}
items: list[dict] = []
with session_scope() as s:
    q = s.query(Run, Experiment, Task).join(Experiment, Run.experiment_id == Experiment.experiment_id).join(Task, Task.task_id == Run.task_id)
    q = q.filter(Run.status == "completed", Run.dashboard.in_(["dashboard_a", "dashboard_b"]), Run.outcome.isnot(None))
    for r, e, t in q.order_by(Run.completed_at).all():
        if a.experiment and e.experiment_id not in a.experiment:
            continue
        if not a.experiment and e.is_pilot and not a.include_pilots:
            continue
        o = r.outcome or {}
        ev = o.get("evidence") or {}
        evidence = {"final_url": ev.get("final_url") or ev.get("page_url"), "matched_text": ev.get("matched_text"), "snippet": ev.get("snippet"),
                    "matched_row": ev.get("matched_row"), "check_method": o.get("verification_method"), "steps_taken": r.total_steps}
        items.append({"item_id": f"judge-real-{len(items) + 1:04d}", "task_description": t.description,
                      "expected_outcome": {"type": t.expected_outcome_type, "value": t.expected_outcome_value},
                      "final_state_evidence": {k: v for k, v in evidence.items() if v is not None},
                      "agent_claim": CLAIM.get(r.termination_reason or "", r.termination_reason),
                      "ground_truth": "success" if r.success else "failure",
                      "evidence_source": o.get("outcome_type") if o.get("outcome_type") in ("url", "text", "db") else "db",
                      "annotation_notes": f"run {r.run_id[:10]} condition {r.condition}{('-' + r.literacy_level) if r.literacy_level else ''} model {r.llm_model}; label from end-state check",
                      "is_synthetic": False})
if not items:
    raise SystemExit("no completed runs on a real dashboard found")
ds = DatasetFile(dataset="judge", version=a.version, is_synthetic=False, description="Task-outcome examples from real agent runs; ground truth from code-based end-state checks.",
                 provenance="REAL RUNS: completed agent runs on Dashboards A/B (real dashboards, synthetic data). Ground truth = code-based end-state check; "
                            "the agent's own claim is recorded but never used as the label. Held out from judge-prompt writing.",
                 items=items)
out = Path(a.out) / f"judge_set_v{a.version}.json"
save_dataset(ds, out)
rep = validate_dataset(ds, min_items=50)
print(out, rep)
print("note: below 100 items" if len(items) < 100 else "meets the usual 100-example size")
