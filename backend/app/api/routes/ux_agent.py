"""UX agent critique endpoint (T6): Nielsen-grounded critique for one supplied screen."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.services.ux_agent.builder import UXAgentError, critique
from app.services.ux_agent.schemas import CritiqueRequest, UXCritiqueResponse

router = APIRouter(prefix="/ux-agent", tags=["ux-agent"])


@router.post("/critique", response_model=UXCritiqueResponse)
def critique_screen(req: CritiqueRequest, db: Session = Depends(get_db)):
    try:
        return critique(req, session=db)
    except UXAgentError as exc:
        raise HTTPException(502, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, detail=str(exc)) from exc
