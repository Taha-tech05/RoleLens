"""Recommendation writer (H3) on the shared LLM client: one interface change per stored finding."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.models import Finding, TraceStepRow
from app.services.llm.client import LLMClient
from app.services.recommendation_writer.writer import Recommendation, write_recommendation

SYSTEM = "You turn one usability finding into one concrete, interface-level change."


def _screenshot(db: Session, row: Finding) -> bytes | None:
    """The trace screenshot of the step that produced the finding, if there is one."""
    if not (row.run_id and row.trace_step_number):
        return None
    step = db.query(TraceStepRow).filter(TraceStepRow.run_id == row.run_id,
                                         TraceStepRow.step_number == row.trace_step_number).first()
    if not (step and step.screenshot_path):
        return None
    root = Path(get_settings().artifacts_dir).resolve()
    full = (root / step.screenshot_path).resolve()
    return full.read_bytes() if root in full.parents and full.exists() else None


def recommend(db: Session, row: Finding, llm: LLMClient | None = None) -> Recommendation:
    llm = llm or LLMClient()

    def model(prompt: str, images: list[bytes]) -> str:
        return llm.complete(system=SYSTEM, messages=[{"role": "user", "content": prompt}],
                            component="recommendation_writer", run_id=row.run_id, images=images or None).text

    finding = {"finding_id": row.finding_id, "category": row.category, "role": row.role, "page": row.page,
               "element": row.element,
               "evidence": row.evidence}
    return write_recommendation(finding, model, _screenshot(db, row))
