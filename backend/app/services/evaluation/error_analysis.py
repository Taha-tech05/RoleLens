"""Error analysis (Assignment 3 Section 8): failure examples grouped by cause, each with what will be done about it.

Everything is derived from stored data (runs, trace_steps, llm_calls) - nothing is written by hand, so the examples
always trace back to a run id (and step number where one exists). Two layers are kept apart:

* agent / environment failures  - the persona agent did not reach the end state or got stuck (these are what the research is about);
* infrastructure failures       - the model provider or key failed (no information about agent behaviour; rerun after the fix).
"""
from __future__ import annotations

import re
from collections import defaultdict

from sqlalchemy import or_

from app.database.connection import session_scope
from app.database.models import LLMCall, Run, TraceStepRow

PLANNED = {
    "rate_limit_429": ("infrastructure", "Client already waits and retries (up to 8x, honouring Retry-After). For the full experiment use a higher-limit/paid tier and cap concurrency; rerun the affected runs."),
    "invalid_api_key_401": ("infrastructure", "Rotate to a valid key in .env; failed runs are reset to pending and rerun (no behavioural data lost)."),
    "provider_tool_use_failed_400": ("infrastructure", "Provider adapter now recovers the model's own JSON from the rejected generation and flags tokens as estimated; keep monitoring the recovered-reply rate."),
    "provider_error_other": ("infrastructure", "Inspect the stored error; add a specific handler or retry rule."),
    "run_failed_infrastructure": ("infrastructure", "Retry policy (2 attempts) then mark failed; investigate cause and reset to pending."),
    "patience_budget_forced_give_up": ("agent", "Expected C3 behaviour, not a bug. Record as an agent-found issue; check with the sensitivity configuration (one step more patience) that the effect is robust."),
    "agent_gave_up": ("agent", "Review the trace and screenshot: genuine barrier (counts as an agent-found issue) or poor reasoning (prompt/model limitation)."),
    "step_budget_exhausted_without_finish": ("agent", "Reached the right state or looped. Keep the 35-step cap (fixed control); if the state was reached, success still counts; consider a clearer finish instruction (identical for all conditions)."),
    "invalid_model_output": ("agent", "Retry-once already applied. If frequent, tighten the JSON-format instructions identically for all conditions or use a model with reliable JSON output."),
    "finished_but_end_state_not_reached": ("agent", "Agent believed it was done but the end-state check failed: strongest evidence of a misleading UI (candidate agent-found issue); verify the outcome query is not too strict."),
    "action_failed": ("agent", "Element not clickable/available or hover blocked by persona level; check whether the control is hidden/unlabelled (the intended constraint) or a real defect."),
    "invalid_first_reply_retried": ("agent", "Retry-once fallback absorbed it. Track the rate per model; prefer a model with a lower first-reply invalid rate."),
}


def _classify_call_error(err: str) -> str:
    if "429" in err or "rate limit" in err.lower() or "RateLimit" in err:
        return "rate_limit_429"
    if "401" in err or "invalid_api_key" in err:
        return "invalid_api_key_401"
    if "tool_use_failed" in err:
        return "provider_tool_use_failed_400"
    return "provider_error_other"


def _clean(text: str, n: int = 220) -> str:
    return re.sub(r"org_\w+", "org_…", " ".join((text or "").split()))[:n]


def error_analysis(experiment_id: str | None = None, min_examples: int = 10, per_cause: int = 4) -> dict:
    items: list[dict] = []
    with session_scope() as s:
        rq = s.query(Run)
        if experiment_id:
            rq = rq.filter(Run.experiment_id == experiment_id)
        else:   # robustness-suite runs have their own report
            rq = rq.filter(or_(Run.experiment_id.is_(None), Run.experiment_id.notlike("robustness-%")))
        runs = {r.run_id: r for r in rq.all()}

        def base(r: Run, cause: str, evidence: str, step: int | None = None) -> dict:
            layer, action = PLANNED[cause]
            return {"cause": cause, "layer": layer, "run_id": r.run_id, "experiment_id": r.experiment_id,
                    "condition": r.condition, "level": r.literacy_level, "task_id": r.task_id, "step": step,
                    "evidence": _clean(evidence), "planned_action": action}

        for r in runs.values():
            if r.status == "failed":
                items.append(base(r, "run_failed_infrastructure", r.error or "run failed"))
            if r.status != "completed":
                continue
            t = r.termination_reason
            if t == "forced_give_up":
                items.append(base(r, "patience_budget_forced_give_up", f"forced give_up after {r.total_steps} steps, {r.backtracks} back-tracks"))
            elif t == "give_up":
                items.append(base(r, "agent_gave_up", f"agent gave up after {r.total_steps} steps"))
            elif t == "step_budget":
                items.append(base(r, "step_budget_exhausted_without_finish", f"{r.total_steps} steps without finish; end state reached={r.success}"))
            elif t == "invalid_output":
                items.append(base(r, "invalid_model_output", "second invalid reply, run stopped"))
            if t == "finish" and r.success is False:
                items.append(base(r, "finished_but_end_state_not_reached", f"agent called finish; check: {(r.outcome or {}).get('reason')}"))

        for c in s.query(LLMCall).filter(LLMCall.status == "error").all():
            r = runs.get(c.run_id)
            if r is None:
                continue
            items.append(base(r, _classify_call_error(c.error or ""), c.error or ""))

        for st in s.query(TraceStepRow).filter(TraceStepRow.run_id.in_(list(runs) or [""])).all():
            r = runs[st.run_id]
            if "failed" in (st.effects or []) and st.action != "invalid":
                items.append(base(r, "action_failed", f"{st.action} on {st.target_text!r}: {(st.execution or {}).get('message')}", st.step_number))
            if ((st.validation or {}).get("attempts") or 1) > 1 and not (st.validation or {}).get("forced"):
                errs = (st.validation or {}).get("errors") or []
                items.append(base(r, "invalid_first_reply_retried", errs[0] if errs else "first reply invalid", st.step_number))

    groups: dict[str, list[dict]] = defaultdict(list)
    for it in items:
        groups[it["cause"]].append(it)
    summary = [{"cause": k, "layer": PLANNED[k][0], "count": len(v), "planned_action": PLANNED[k][1],
                "examples": v[:per_cause]} for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))]
    return {"experiment_id": experiment_id, "total_failure_examples": len(items),
            "agent_layer_examples": sum(1 for i in items if i["layer"] == "agent"),
            "infrastructure_layer_examples": sum(1 for i in items if i["layer"] == "infrastructure"),
            "meets_min_examples": len(items) >= min_examples, "min_required": min_examples,
            "causes": summary, "all_examples": items}


def to_markdown(rep: dict) -> str:
    out = ["# Error analysis", "",
           f"Failure examples found: **{rep['total_failure_examples']}** "
           f"({rep['agent_layer_examples']} agent/environment, {rep['infrastructure_layer_examples']} infrastructure). "
           f"Required minimum: {rep['min_required']} -> {'met' if rep['meets_min_examples'] else 'NOT met'}.", ""]
    for g in rep["causes"]:
        out += [f"## {g['cause']} ({g['layer']}, n={g['count']})", f"**What will be done:** {g['planned_action']}", ""]
        for e in g["examples"]:
            cond = e["condition"] + ("-" + e["level"] if e["level"] else "")
            step = " step " + str(e["step"]) if e["step"] else ""
            out.append("- run `" + e["run_id"] + "` " + cond + " " + e["task_id"] + step + ": " + e["evidence"])
        out.append("")
    return "\n".join(out)
