from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Experiment, LLMCall, Run

router = APIRouter(prefix="/runs", tags=["runs"])

_COLS = ["run_id", "experiment_id", "dashboard", "role", "task_id", "condition", "literacy_level", "digital_skill",
         "repetition", "status", "success", "outcome_type", "judge_based", "termination_reason", "total_steps",
         "backtracks", "abandoned", "total_cost", "total_latency", "initial_state_hash", "persona_config_version",
         "llm_provider", "llm_model"]


def run_dict(r: Run) -> dict:
    return {c: getattr(r, c) for c in _COLS}


@router.get("")
def list_runs(experiment_id: str | None = None, status: str | None = None, dashboard: str | None = None, latest: bool = False, limit: int = 200,
              db: Session = Depends(get_db)):
    q = db.query(Run)
    if experiment_id:
        q = q.filter(Run.experiment_id == experiment_id)
    if status:
        q = q.filter(Run.status == status)
    if dashboard:
        q = q.filter(Run.dashboard == dashboard)
    if latest and dashboard and not experiment_id:   # only the most recent batch started for this site
        newest = (db.query(Experiment.experiment_id).join(Run, Run.experiment_id == Experiment.experiment_id)
                  .filter(Run.dashboard == dashboard).order_by(Experiment.created_at.desc()).first())
        q = q.filter(Run.experiment_id == (newest[0] if newest else None))
    return [run_dict(r) for r in q.order_by(Run.order_index, Run.run_id).limit(limit).all()]


@router.get("/{run_id}")
def get_run(run_id: str, db: Session = Depends(get_db)):
    r = db.get(Run, run_id)
    if not r:
        raise HTTPException(404, "run not found")
    d = run_dict(r)
    d.update(outcome=r.outcome, reset_metadata=r.reset_metadata, persona_config=r.persona_config)
    return d


@router.get("/{run_id}/llm-calls")
def run_llm_calls(run_id: str, db: Session = Depends(get_db)):
    rows = db.query(LLMCall).filter(LLMCall.run_id == run_id).order_by(LLMCall.created_at).all()
    return [{"call_id": c.call_id, "component": c.component, "model": c.model, "input_tokens": c.input_tokens,
             "output_tokens": c.output_tokens, "tokens_source": c.tokens_source, "cost_usd": c.cost_usd,
             "latency_ms": c.latency_ms, "status": c.status} for c in rows]
