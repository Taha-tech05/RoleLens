"""AI-evaluation summary for the live demo (Assignment 3 Section 8): metrics, error analysis and an HONEST checklist.

The checklist is computed from the data, not hand-ticked: an item is `done` only when the evidence exists.
"""
from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from app.core.ttl_cache import ttl_cached
from app.core.config import get_settings
from app.database.connection import session_scope
from app.database.models import EvaluationItem, LLMCall, Run
from app.services.evaluation.error_analysis import error_analysis, to_markdown
from app.services.evaluation.performance import performance_report
from app.services.llm.cost_tracker import CostTracker
from app.services.persona_engine.config import default_config
from app.services.persona_engine.freeze import is_frozen

router = APIRouter(prefix="/evaluation", tags=["evaluation"])
REAL_DASHBOARDS = {"dashboard_a", "dashboard_b"}


def _checklist(perf: dict, err: dict, experiment_id: str | None) -> list[dict]:
    s = get_settings()
    with session_scope() as db:
        q = db.query(Run).filter(Run.status == "completed")
        if experiment_id:
            q = q.filter(Run.experiment_id == experiment_id)
        runs = q.all()
        items = db.query(EvaluationItem).all()
    real = [r for r in runs if r.dashboard in REAL_DASHBOARDS]
    a_conds = {(r.condition, r.literacy_level) for r in runs if r.dashboard == "dashboard_a"}
    frozen = is_frozen(default_config().version)
    priced = CostTracker(s.llm_pricing_file).pricing.get(s.llm_model) is not None
    conds = {r.condition for r in runs}

    def item(id_, label, status, detail):
        return {"id": id_, "label": label, "status": status, "detail": detail}

    return [
        item("metrics", "Metrics suited to agents (success, steps, tool-call success, first-reply validity)",
             "done" if perf["n_completed"] else "pending", f"{perf['n_completed']} completed runs measured"),
        item("baseline", "Baseline comparison (C1 generic, C2 prompt-only vs C3 enforced)",
             "done" if {"C1", "C2", "C3"} <= conds else "pending", f"conditions with completed runs: {sorted(conds)}"),
        item("error_analysis", "Error analysis: at least 10 failure examples grouped by cause, with actions",
             "done" if err["meets_min_examples"] else "pending",
             f"{err['total_failure_examples']} examples ({err['agent_layer_examples']} agent, {err['infrastructure_layer_examples']} infrastructure)"),
        item("latency", "Latency per request: median and 95th percentile",
             "done" if perf["overall"]["latency_ms_median"] is not None else "pending",
             f"median {perf['overall']['latency_ms_median']}, p95 {perf['overall']['latency_ms_p95']} ms"),
        item("failure_fallback", "Failure and fallback rate",
             "done" if perf["overall"]["requests"] else "pending",
             f"failure {perf['overall']['failure_rate']}, retry fallback {perf['overall']['retry_fallback_rate']}"),
        item("cost", "Cost per request", "done" if priced else "pending",
             "price configured" if priced else f"no price for model {s.llm_model!r} in llm_pricing.json (not guessed)"),
        item("real_dashboards", "Runs on the real dashboards (A and B)",
             "done" if {r.dashboard for r in real} == REAL_DASHBOARDS else "partial" if real else "pending",
             f"dashboards with completed runs: {sorted({r.dashboard for r in real})}"),
        item("frozen_config", "Persona Engine parameters frozen (needed before the primary experiment)",
             "done" if frozen else "pending", "frozen" if frozen else "run scripts/freeze_persona_config.py at the end of week 3"),
        item("first_experiment", "R&D first experiment on Dashboard A (C1/C2/C3, low/high) against the baseline",
             "done" if frozen and len(a_conds) >= 5 else "pending",
             f"Dashboard A configurations run so far: {len(a_conds)} of 5; frozen config: {frozen}"),
        item("test_set", "Labelled test set (>=50) for the agents = planted issues (labels usable only after the freeze)",
             "pending" if not frozen else "partial", "Taha 30 + Hasan 27 planted issues exist; unblinding is gated by the freeze"),
        item("datasets", "Labelled sets I prepare for others' components (judge, UX critique)",
             "partial" if any(i.dataset in ("judge", "ux_critique") for i in items) else "pending",
             "committed sets are SYNTHETIC stand-ins; real versions pending"),
        item("live_results", "Results presented live (dashboard)", "done", "this page"),
    ]


@router.get("/summary")
@ttl_cached(30)   # ~20 database queries; reused for 30 s so the Results page opens fast
def summary(experiment_id: str | None = None):
    perf = performance_report(experiment_id)
    err = error_analysis(experiment_id)
    err_trim = {k: v for k, v in err.items() if k != "all_examples"}
    return {"performance": perf, "error_analysis": err_trim, "checklist": _checklist(perf, err, experiment_id)}


@router.get("/error-analysis.md", response_class=PlainTextResponse)
def error_analysis_markdown(experiment_id: str | None = None):
    return to_markdown(error_analysis(experiment_id))


@router.get("/llm-calls")
def llm_calls(limit: int = 50, component: str | None = None, status: str | None = None):
    """AI observability view: recent model calls with model, prompt version/hash, tokens, latency, cost and errors."""
    with session_scope() as db:
        q = db.query(LLMCall).order_by(LLMCall.created_at.desc())
        if component:
            q = q.filter(LLMCall.component == component)
        if status:
            q = q.filter(LLMCall.status == status)
        rows = q.limit(min(limit, 500)).all()
        return [{"call_id": c.call_id, "run_id": c.run_id, "component": c.component, "provider": c.provider, "model": c.model,
                 "model_version": c.model_version, "prompt_version": c.prompt_version, "prompt_hash": c.prompt_hash,
                 "input_tokens": c.input_tokens, "output_tokens": c.output_tokens, "tokens_source": c.tokens_source,
                 "latency_ms": c.latency_ms, "cost_usd": c.cost_usd, "status": c.status,
                 "error": (c.error or "")[:200] or None, "created_at": c.created_at.isoformat()} for c in rows]


@router.get("/robustness")
@ttl_cached(30)
def robustness():
    """Robustness and safety results (prompt injection, noisy pages, out-of-scope tasks) per stored robustness experiment."""
    from app.database.models import Experiment
    from app.services.evaluation import robustness as rob
    with session_scope() as db:
        exps = db.query(Experiment).filter(Experiment.experiment_id.like("robustness-%")).all()
        ids = [(e.experiment_id, e.llm_model) for e in exps]
    out = []
    for eid, model in ids:
        rows = rob.load_rows(eid)
        if rows:
            out.append({"experiment_id": eid, "model": model, "runs": len(rows), "summary": rob.summarize(rows)})
    return out
