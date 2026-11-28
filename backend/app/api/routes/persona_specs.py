"""Persona-spec drafting endpoint (T5): owner form -> unconfirmed persona drafts."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schemas.persona import Level
from app.services.persona_spec_builder.builder import draft_all
from app.services.persona_spec_builder.schemas import CrawlSummary, DraftResponse, OwnerForm

router = APIRouter(prefix="/persona-specs", tags=["persona-specs"])


class DraftRequest(BaseModel):
    form: OwnerForm
    crawl_summary: CrawlSummary | None = None
    levels: list[Level] = ["low", "high"]
    suggest_tasks: bool = True


@router.post("/draft", response_model=DraftResponse)
def draft_persona_specs(req: DraftRequest):
    try:
        return draft_all(form=req.form, crawl_summary=req.crawl_summary, levels=req.levels,
                         suggest_tasks=req.suggest_tasks)
    except (ValueError, RuntimeError) as exc:  # model reply still invalid after repair, or the LLM call failed
        raise HTTPException(502, detail=str(exc)) from exc
