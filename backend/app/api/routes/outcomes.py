from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Run

router = APIRouter(prefix="/outcomes", tags=["outcomes"])


@router.get("/{run_id}")
def get_outcome(run_id: str, db: Session = Depends(get_db)):
    r = db.get(Run, run_id)
    if not r or not r.outcome:
        raise HTTPException(404, "no outcome recorded for run")
    return r.outcome
