"""Experiment endpoints: status, CSV export, background start."""
import threading

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Experiment, Run

router = APIRouter(prefix="/experiments", tags=["experiments"])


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
    if not db.get(Experiment, experiment_id):
        raise HTTPException(404, "experiment not found")
    from app.services.experiments.runner import ExperimentRunner

    def work():
        ExperimentRunner.from_settings().run(experiment_id)
    threading.Thread(target=work, daemon=True).start()
    return {"started": experiment_id}
