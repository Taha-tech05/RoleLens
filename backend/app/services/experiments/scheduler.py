"""Run bookkeeping: creation, duplicate prevention, claiming, retry policy, crash recovery (A6 9.4)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.database.connection import session_scope
from app.database.models import Experiment, Finding, Run, TraceStepRow
from app.schemas.run import RunMatrixConfig
from app.services.experiments.randomizer import build_ordered_runs


def experiment_id_for(cfg: RunMatrixConfig, pilot: bool = False) -> str:
    h = hashlib.sha1(cfg.model_dump_json().encode()).hexdigest()[:8]
    return f"{'pilot' if pilot else 'exp'}-{cfg.name}-s{cfg.seed}-{h}"


def create_experiment(cfg: RunMatrixConfig, *, pilot: bool = False, limit: int | None = None,
                      llm_provider: str | None = None, llm_model: str | None = None) -> str:
    """Idempotent: re-creating the same experiment never duplicates runs."""
    eid = experiment_id_for(cfg, pilot)
    runs = build_ordered_runs(cfg)
    if limit:
        runs = runs[:limit]
    with session_scope() as s:
        if s.get(Experiment, eid) is None:
            s.add(Experiment(experiment_id=eid, name=cfg.name, seed=cfg.seed, config={**cfg.model_dump(), "pilot_limit": limit},
                             persona_config_version=cfg.persona_config_version, is_pilot=pilot,
                             llm_provider=llm_provider, llm_model=llm_model, status="created"))
            s.flush()
        existing = {k for (k,) in s.query(Run.run_key).filter(Run.experiment_id == eid)}
        for sp in runs:
            if sp.run_key in existing:
                continue
            rid = hashlib.sha1(f"{eid}|{sp.run_key}".encode()).hexdigest()[:20]
            s.add(Run(run_id=rid, experiment_id=eid, run_key=sp.run_key, order_index=sp.order_index,
                      dashboard=sp.dashboard, role=sp.role, task_id=sp.task_id, condition=sp.condition,
                      literacy_level=sp.level, digital_skill=sp.level, repetition=sp.repetition, status="pending",
                      llm_provider=llm_provider, llm_model=llm_model))
    return eid


def recover_incomplete(experiment_id: str) -> int:
    """After a crash: runs left in 'running' go back to pending (their partial data is wiped on re-claim)."""
    with session_scope() as s:
        rows = s.query(Run).filter(Run.experiment_id == experiment_id, Run.status == "running").all()
        for r in rows:
            r.status = "pending"
        return len(rows)


def next_pending(s: Session, experiment_id: str) -> Run | None:
    return (s.query(Run).filter(Run.experiment_id == experiment_id, Run.status == "pending")
            .order_by(Run.order_index).first())


def claim(run_id: str) -> int:
    """Mark running, bump the attempt counter, wipe partial data of earlier attempts. Returns attempt number."""
    with session_scope() as s:
        r = s.get(Run, run_id)
        r.status, r.attempts, r.started_at, r.error = "running", r.attempts + 1, datetime.now(timezone.utc), None
        r.success = r.outcome = r.completed_at = None
        s.query(TraceStepRow).filter(TraceStepRow.run_id == run_id).delete()
        s.query(Finding).filter(Finding.run_id == run_id).delete()
        return r.attempts


def fail(run_id: str, error: str, max_attempts: int) -> None:
    with session_scope() as s:
        r = s.get(Run, run_id)
        r.error = error[:2000]
        r.status = "failed" if r.attempts >= max_attempts else "pending"   # retry policy


def counts(experiment_id: str) -> dict[str, int]:
    from sqlalchemy import func
    with session_scope() as s:
        return dict(s.query(Run.status, func.count()).filter(Run.experiment_id == experiment_id).group_by(Run.status).all())
