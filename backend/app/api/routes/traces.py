"""Trace + screenshot access for Hasan's replay UI."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.connection import get_db
from app.database.models import TraceStepRow
from app.schemas.trace import TraceStep

router = APIRouter(prefix="/traces", tags=["traces"])


def to_schema(r: TraceStepRow) -> TraceStep:
    return TraceStep(run_id=r.run_id, condition=r.condition or "", step=r.step_number, action=r.action,
                     target_id=r.target_id, screenshot_path=r.screenshot_path, reasoning=r.reasoning,
                     reported_issue=r.reported_issue, timestamp=r.timestamp, action_input=r.action_input,
                     observation=r.observation, screenshot_before_path=r.screenshot_before_path,
                     validation=r.validation, execution=r.execution, effects=r.effects or [],
                     page_url=r.page_url, target_text=r.target_text, target_descriptor=r.target_descriptor)


@router.get("/{run_id}", response_model=list[TraceStep])
def get_trace(run_id: str, db: Session = Depends(get_db)):
    rows = db.query(TraceStepRow).filter(TraceStepRow.run_id == run_id).order_by(TraceStepRow.step_number).all()
    if not rows:
        raise HTTPException(404, "no trace for run")
    return [to_schema(r) for r in rows]


@router.get("/{run_id}/screenshot/{step}")
def get_screenshot(run_id: str, step: int, before: bool = False, db: Session = Depends(get_db)):
    r = (db.query(TraceStepRow).filter(TraceStepRow.run_id == run_id, TraceStepRow.step_number == step).first())
    path = (r.screenshot_before_path if before else r.screenshot_path) if r else None
    if not path:
        raise HTTPException(404, "screenshot not found")
    root = Path(get_settings().artifacts_dir).resolve()
    full = (root / path).resolve()
    if root not in full.parents or not full.exists():  # prevent path traversal
        raise HTTPException(404, "screenshot not found")
    return FileResponse(full)
