"""Persona endpoints + a Persona Engine preview endpoint (feed it HTML, see low/medium/high views)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Persona as PersonaRow
from app.schemas.persona import PersonaSpec

router = APIRouter(prefix="/personas", tags=["personas"])


def row_to_persona(r: PersonaRow) -> PersonaSpec:
    return PersonaSpec(persona_id=r.persona_id, role=r.role, literacy=r.literacy, digital_skill=r.digital_skill,
                       constraints=r.constraints or [], narrative=r.narrative,
                       confirmed_by_owner=r.confirmed_by_owner, dashboard=r.dashboard)


@router.post("", response_model=PersonaSpec)
def create_persona(p: PersonaSpec, db: Session = Depends(get_db)):
    pid = p.persona_id or f"{p.dashboard or 'any'}-{p.role}-{p.literacy}-{p.digital_skill}"
    row = db.get(PersonaRow, pid) or PersonaRow(persona_id=pid)
    row.dashboard, row.role, row.literacy, row.digital_skill = p.dashboard, p.role, p.literacy, p.digital_skill
    row.constraints, row.narrative, row.confirmed_by_owner = p.constraints, p.narrative, p.confirmed_by_owner
    db.add(row)
    return p.model_copy(update={"persona_id": pid})


@router.get("", response_model=list[PersonaSpec])
def list_personas(db: Session = Depends(get_db)):
    return [row_to_persona(r) for r in db.query(PersonaRow).order_by(PersonaRow.persona_id).all()]


class PreviewRequest(BaseModel):
    html: str
    levels: list[str] = ["low", "medium", "high"]


@router.post("/engine-preview")
def engine_preview(req: PreviewRequest):
    """Run the Persona Engine on supplied HTML at several levels (diagnostic endpoint)."""
    from app.services.persona_engine.demo import preview_html
    try:
        return preview_html(req.html, req.levels)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
