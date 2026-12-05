"""Experiment endpoints: options, launch from the UI, status, CSV export, background start/resume."""
import threading

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import get_db, session_scope
from app.database.models import Experiment, Persona, Run, Task

log = get_logger("rolelens.experiments")
_THREADS: dict[str, threading.Thread] = {}

router = APIRouter(prefix="/experiments", tags=["experiments"])


class LaunchRequest(BaseModel):
    dashboards: list[str] = Field(min_length=1)
    name: str = Field(min_length=1, max_length=60, pattern=r"^[A-Za-z0-9._-]+$")
    repetitions: int = Field(default=1, ge=1, le=3)
    pilot_limit: int | None = Field(default=10, ge=1, le=300, description="run only the first N runs of the randomised order; null = the full design (needs a frozen config)")
    seed: int = 2026
    tasks_per_role: int | None = Field(default=None, ge=1, le=20)
    custom_persona: bool = Field(default=False, description="use the persona(s) the owner described instead of the low/high pair")


def _start_background(experiment_id: str, allow_unfrozen: bool, config_version: str | None) -> bool:
    """Run (or resume) an experiment in a background thread; a Playwright browser is created inside that thread."""
    t = _THREADS.get(experiment_id)
    if t and t.is_alive():
        return False
    from app.services.experiments.runner import ExperimentRunner

    def work():
        try:
            ExperimentRunner.from_settings(allow_unfrozen_config=allow_unfrozen, persona_config_version=config_version).run(experiment_id)
        except Exception as exc:                       # surfaced in the experiment status, never swallowed silently
            log.error("experiment_failed", extra={"experiment_id": experiment_id}, exc_info=exc)
            with session_scope() as s:
                e = s.get(Experiment, experiment_id)
                if e:
                    e.status = f"error: {type(exc).__name__}"
    th = threading.Thread(target=work, daemon=True)
    _THREADS[experiment_id] = th
    th.start()
    return True


@router.get("/options")
def options(db: Session = Depends(get_db)):
    """What the UI can launch: dashboards that have tasks, their roles and task counts, personas available, model and safety settings."""
    from app.services.persona_engine.config import default_config
    from app.services.persona_engine.freeze import is_frozen
    s = get_settings()
    dashes: dict[str, dict] = {}
    for t in db.query(Task).all():
        d = dashes.setdefault(t.dashboard, {"roles": {}, "personas": 0})
        d["roles"][t.role] = d["roles"].get(t.role, 0) + 1
    for p in db.query(Persona).filter(Persona.confirmed_by_owner.is_(True)).all():
        if p.dashboard in dashes:
            dashes[p.dashboard]["personas"] += 1
    v = default_config().version
    return {"dashboards": dashes, "model": s.llm_model, "provider": s.llm_provider, "step_budget": s.step_budget,
            "cost_cap_usd": s.experiment_cost_cap_usd, "persona_config": v, "frozen": is_frozen(v)}


@router.post("/launch")
def launch(req: LaunchRequest):
    """Create an experiment from the loaded tasks and personas and start it in the background (B2: end-to-end from the UI)."""
    from app.services.experiments import scheduler
    from app.services.experiments.matrix_builder import MatrixError, build_real_matrix
    from app.services.experiments.randomizer import generate_run_specs
    from app.services.persona_engine.config import default_config
    from app.services.persona_engine.freeze import is_frozen
    version = default_config().version
    frozen = is_frozen(version)
    if req.pilot_limit is None and not frozen:
        raise HTTPException(400, "the full design needs frozen Persona Engine parameters (scripts/freeze_persona_config.py); use a pilot limit")
    try:
        cfg = build_real_matrix(req.dashboards, seed=req.seed, name=req.name, repetitions=req.repetitions,
                                tasks_per_role=req.tasks_per_role, persona_config_version=version if frozen else None,
                                custom_persona=req.custom_persona)
    except MatrixError as exc:
        raise HTTPException(400, str(exc))
    st = get_settings()
    eid = scheduler.create_experiment(cfg, pilot=req.pilot_limit is not None, limit=req.pilot_limit,
                                      llm_provider=st.llm_provider, llm_model=st.llm_model)
    started = _start_background(eid, allow_unfrozen=not frozen, config_version=version if frozen else None)
    planned = min(req.pilot_limit or 10**9, len(generate_run_specs(cfg)))
    return {"experiment_id": eid, "planned_runs": planned, "frozen_config": frozen, "started": started, "model": st.llm_model}


@router.get("")
def list_experiments(db: Session = Depends(get_db)):
    return [{"experiment_id": e.experiment_id, "name": e.name, "seed": e.seed, "status": e.status,
             "is_pilot": e.is_pilot, "llm_provider": e.llm_provider} for e in db.query(Experiment).all()]


@router.get("/{experiment_id}")
def experiment_status(experiment_id: str, db: Session = Depends(get_db)):
    e = db.get(Experiment, experiment_id)
    if not e:
        raise HTTPException(404, "experiment not found")
    counts = dict(db.query(Run.status, func.count()).filter(Run.experiment_id == experiment_id)
                  .group_by(Run.status).all())
    cost = db.query(func.sum(Run.total_cost)).filter(Run.experiment_id == experiment_id).scalar()
    return {"experiment_id": e.experiment_id, "seed": e.seed, "config": e.config, "status": e.status,
            "run_counts": counts, "cost_so_far": cost, "persona_config_version": e.persona_config_version,
            "llm_provider": e.llm_provider, "llm_model": e.llm_model}


@router.get("/{experiment_id}/results.csv", response_class=PlainTextResponse)
def results_csv(experiment_id: str):
    from app.services.experiments.exporter import results_csv_text
    return results_csv_text(experiment_id)


@router.post("/{experiment_id}/start")
def start(experiment_id: str, db: Session = Depends(get_db)):
    """Resume/start an experiment in a background thread (uses the registered dashboards)."""
    e = db.get(Experiment, experiment_id)
    if not e:
        raise HTTPException(404, "experiment not found")
    from app.services.persona_engine.freeze import is_frozen
    version = e.persona_config_version
    started = _start_background(experiment_id, allow_unfrozen=not (version and is_frozen(version)), config_version=version)
    return {"started": experiment_id, "already_running": not started}
