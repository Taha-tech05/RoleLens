"""Review-label interface (Hasan's review UI writes here; Ali's precision metric reads)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Label
from app.schemas.labels import ReviewLabel

router = APIRouter(prefix="/labels", tags=["labels"])


@router.post("", response_model=ReviewLabel)
def add_label(l: ReviewLabel, db: Session = Depends(get_db)):
    # A reviewer has one verdict per finding: a new click replaces the old one instead of adding a conflict.
    db.query(Label).filter(Label.item_id == l.finding_id, Label.reviewer == l.reviewer).delete()
    db.add(Label(item_id=l.finding_id, reviewer=l.reviewer, verdict=l.verdict, note=l.note))
    return l


@router.get("", response_model=list[ReviewLabel])
def list_labels(db: Session = Depends(get_db)):
    return [ReviewLabel(finding_id=r.item_id, reviewer=r.reviewer, verdict=r.verdict, note=r.note or "")
            for r in db.query(Label).order_by(Label.label_id).all()]
