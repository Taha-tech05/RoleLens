"""Performance, reliability and agent-behaviour metrics from the database (Assignment 3, Section 8 / Table 5).

Table 5 asks for, for agents: task success rate, correct tool selection, tool-call success rate, steps per task; and for
EVERY AI component: latency (median and 95th percentile), cost per request, failure and fallback rate. Definitions
(also shown in the UI):

* request            = one model call (a row in llm_calls); failure = status 'error' (after the client's own rate-limit retries).
* latency            = wall-clock milliseconds of successful model calls (median / p95), per request.
* cost per request   = mean cost_usd over calls WITH a configured price; NULL when no price is configured (never guessed).
* fallback rate      = share of agent steps that needed the retry-once fallback (first reply invalid), PLUS the share of
                       real-provider calls whose reply was recovered from a provider-rejected generation (tokens flagged 'estimated').
* tool-call success  = element actions (click/type/select/hover) whose execution succeeded / all element actions.
* correct tool sel.  = steps whose action was valid and legal on the FIRST reply (no retry, id was in the observation) / model-chosen steps.
                       (Whether the action was the RIGHT one for the task is what task success measures.)
"""
from __future__ import annotations

import numpy as np
from sqlalchemy import or_

from app.database.connection import session_scope
from app.database.models import LLMCall, Run, TraceStepRow

ELEMENT_ACTIONS = {"click", "type", "select", "hover"}


def _pct(values: list[float], q: float) -> float | None:
    return float(np.percentile(values, q)) if values else None


def _call_stats(calls: list[LLMCall]) -> dict:
    ok = [c for c in calls if c.status == "ok"]
    lat = [c.latency_ms for c in ok if c.latency_ms is not None]
    priced = [c.cost_usd for c in ok if c.cost_usd is not None]
    recovered = [c for c in ok if c.tokens_source == "estimated" and c.provider != "mock"]
    return {
        "requests": len(calls), "ok": len(ok), "errors": len(calls) - len(ok),
        "failure_rate": (len(calls) - len(ok)) / len(calls) if calls else None,
        "latency_ms_median": _pct(lat, 50), "latency_ms_p95": _pct(lat, 95),
        "input_tokens_mean": float(np.mean([c.input_tokens for c in ok])) if ok else None,
        "output_tokens_mean": float(np.mean([c.output_tokens for c in ok])) if ok else None,
        "requests_with_price": len(priced), "cost_per_request_usd": float(np.mean(priced)) if priced else None,
        "cost_status": "known" if ok and len(priced) == len(ok) else "price_not_configured" if not priced else "partial",
        "recovered_provider_replies": len(recovered),
        "recovered_rate": len(recovered) / len(ok) if ok else None,
    }


def _agent_stats(steps: list[TraceStepRow]) -> dict:
    model_steps = [s for s in steps if not (s.validation or {}).get("forced")]
    element = [s for s in model_steps if s.action in ELEMENT_ACTIONS]
    exec_ok = [s for s in element if (s.execution or {}).get("ok")]
    first_try = [s for s in model_steps if (s.validation or {}).get("valid") and (s.validation or {}).get("attempts") == 1]
    retried = [s for s in model_steps if ((s.validation or {}).get("attempts") or 1) > 1]
    return {
        "steps": len(steps), "model_chosen_steps": len(model_steps), "forced_steps": len(steps) - len(model_steps),
        "tool_call_success_rate": len(exec_ok) / len(element) if element else None,
        "first_reply_valid_rate": len(first_try) / len(model_steps) if model_steps else None,
        "retry_fallback_rate": len(retried) / len(model_steps) if model_steps else None,
        "element_actions": len(element),
    }


def _config(r: Run) -> str:
    return r.condition if not r.literacy_level else f"{r.condition}-{r.literacy_level}"


def performance_report(experiment_id: str | None = None) -> dict:
    with session_scope() as s:
        rq = s.query(Run)
        if experiment_id:
            rq = rq.filter(Run.experiment_id == experiment_id)
        else:   # robustness-suite runs have their own report
            rq = rq.filter(or_(Run.experiment_id.is_(None), Run.experiment_id.notlike("robustness-%")))
        runs = rq.all()
        run_ids = {r.run_id for r in runs}
        calls = [c for c in s.query(LLMCall).all() if (c.run_id in run_ids) or (experiment_id is None and c.run_id is None)]
        steps = [t for t in s.query(TraceStepRow).all() if t.run_id in run_ids]
        by_run_calls: dict[str, list[LLMCall]] = {}
        for c in calls:
            by_run_calls.setdefault(c.run_id, []).append(c)
        by_run_steps: dict[str, list[TraceStepRow]] = {}
        for t in steps:
            by_run_steps.setdefault(t.run_id, []).append(t)
        completed = [r for r in runs if r.status == "completed"]

        def group(rs: list[Run]) -> dict:
            ids = {r.run_id for r in rs}
            lat = [r.total_latency for r in rs if r.total_latency is not None]
            st = [t for r in rs for t in by_run_steps.get(r.run_id, [])]
            cs = [c for r in rs for c in by_run_calls.get(r.run_id, [])]
            n_steps = [r.total_steps for r in rs]
            cost = [r.total_cost for r in rs if r.total_cost is not None]
            return {
                "runs": len(rs), "success_rate": float(np.mean([bool(r.success) for r in rs])) if rs else None,
                "abandonment_rate": float(np.mean([bool(r.abandoned) for r in rs])) if rs else None,
                "steps_per_task_mean": float(np.mean(n_steps)) if n_steps else None,
                "steps_per_task_median": _pct(n_steps, 50),
                "run_latency_s_median": _pct(lat, 50), "run_latency_s_p95": _pct(lat, 95),
                "tokens_per_run_mean": float(np.mean([r.total_tokens for r in rs])) if rs else None,
                "cost_per_run_usd": float(np.mean(cost)) if cost and len(cost) == len(rs) else None,
                **_agent_stats(st), **{f"call_{k}": v for k, v in _call_stats(cs).items()},
            }

        configs = sorted({_config(r) for r in completed})
        return {
            "experiment_id": experiment_id, "n_runs": len(runs), "n_completed": len(completed),
            "overall": {**_call_stats(calls), **_agent_stats(steps)},
            "by_config": {c: group([r for r in completed if _config(r) == c]) for c in configs},
            "models": sorted({r.llm_model for r in runs if r.llm_model}),
            "definitions": __doc__,
        }
