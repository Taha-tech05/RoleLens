"""Results export (A6 9.5): the CSV is derived purely from stored database records (reproducible)."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from sqlalchemy import func

from app.database.connection import session_scope
from app.database.models import Finding, LLMCall, Run, TraceStepRow

COLUMNS = ["run_id", "experiment_id", "dashboard", "role", "task_id", "condition", "literacy_level", "digital_skill",
           "repetition", "success", "steps", "backtracks", "abandoned", "cost", "latency", "initial_state_hash",
           "outcome_type", "judge_based", "status", "termination_reason", "tokens", "llm_latency_s", "llm_provider",
           "llm_model", "persona_config_version", "run_key"]


def results_rows(experiment_id: str, include_incomplete: bool = False) -> list[dict]:
    with session_scope() as s:
        q = s.query(Run).filter(Run.experiment_id == experiment_id)
        if not include_incomplete:
            q = q.filter(Run.status == "completed")
        rows = []
        for r in q.order_by(Run.order_index).all():
            lat = s.query(func.sum(LLMCall.latency_ms)).filter(LLMCall.run_id == r.run_id).scalar()
            rows.append({"run_id": r.run_id, "experiment_id": r.experiment_id, "dashboard": r.dashboard, "role": r.role,
                         "task_id": r.task_id, "condition": r.condition, "literacy_level": r.literacy_level or "",
                         "digital_skill": r.digital_skill or "", "repetition": r.repetition, "success": r.success,
                         "steps": r.total_steps, "backtracks": r.backtracks, "abandoned": r.abandoned,
                         "cost": r.total_cost, "latency": r.total_latency, "initial_state_hash": r.initial_state_hash,
                         "outcome_type": r.outcome_type, "judge_based": r.judge_based, "status": r.status,
                         "termination_reason": r.termination_reason, "tokens": r.total_tokens,
                         "llm_latency_s": round(lat / 1000, 3) if lat else None, "llm_provider": r.llm_provider,
                         "llm_model": r.llm_model, "persona_config_version": r.persona_config_version,
                         "run_key": r.run_key})
        return rows


def _write(rows: list[dict], out) -> None:
    w = csv.DictWriter(out, fieldnames=COLUMNS)
    w.writeheader()
    w.writerows(rows)


def results_csv_text(experiment_id: str) -> str:
    buf = io.StringIO()
    _write(results_rows(experiment_id), buf)
    return buf.getvalue()


def write_results_csv(experiment_id: str, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as f:
        _write(results_rows(experiment_id), f)
    return p


def write_traces_jsonl(experiment_id: str, path: str | Path) -> Path:
    """Detailed traces, kept separate from the summary CSV."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with session_scope() as s, p.open("w", encoding="utf-8") as f:
        runs = s.query(Run).filter(Run.experiment_id == experiment_id, Run.status == "completed").order_by(Run.order_index)
        for r in runs:
            for st in s.query(TraceStepRow).filter(TraceStepRow.run_id == r.run_id).order_by(TraceStepRow.step_number):
                f.write(json.dumps({"run_id": r.run_id, "condition": r.condition, "step": st.step_number,
                                    "action": st.action, "target_id": st.target_id, "action_input": st.action_input,
                                    "reasoning": st.reasoning, "reported_issue": st.reported_issue,
                                    "page_url": st.page_url, "target_text": st.target_text,
                                    "target_descriptor": st.target_descriptor, "effects": st.effects,
                                    "validation": st.validation, "execution": st.execution,
                                    "screenshot_path": st.screenshot_path, "observation": st.observation,
                                    "timestamp": st.timestamp.isoformat()}, default=str) + "\n")
    return p


FINDING_COLUMNS = ["finding_id", "run_id", "source", "category", "role", "task_id", "page", "element", "fingerprint",
                   "trace_step_number", "condition", "literacy_level", "issue_type", "description"]


def write_findings_csv(experiment_id: str, path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with session_scope() as s, p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FINDING_COLUMNS)
        w.writeheader()
        q = (s.query(Finding, Run).join(Run, Finding.run_id == Run.run_id)
             .filter(Run.experiment_id == experiment_id, Run.status == "completed"))
        for fd, r in q:
            ev = fd.evidence if isinstance(fd.evidence, dict) else {}
            w.writerow({"finding_id": fd.finding_id, "run_id": fd.run_id, "source": fd.source, "category": fd.category,
                        "role": fd.role, "task_id": fd.task_id, "page": fd.page, "element": fd.element,
                        "fingerprint": fd.fingerprint, "trace_step_number": fd.trace_step_number,
                        "condition": r.condition, "literacy_level": r.literacy_level or "",
                        "issue_type": ev.get("issue_type"), "description": ev.get("description")})
    return p
