"""Findings from every source (agent, ux_agent, axe, detector) for the report and review pages."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Finding, Run
from app.schemas.finding import FindingSchema
from app.services.llm.structured import StructuredOutputError
from app.services.recommendation_writer.service import recommend
from app.services.recommendation_writer.writer import Recommendation

router = APIRouter(prefix="/findings", tags=["findings"])
COLUMNS = ("finding_id", "run_id", "source", "category", "severity", "role", "task_id", "page", "element",
           "evidence", "fingerprint", "trace_step_number")


def to_schema(row: Finding) -> FindingSchema:
    data = {c: getattr(row, c) for c in COLUMNS}
    # the table has no issue_type column; producers keep it inside evidence
    issue_type = row.evidence.get("issue_type") if isinstance(row.evidence, dict) else None
    return FindingSchema(**data, issue_type=issue_type)


@router.get("", response_model=list[FindingSchema])
def list_findings(run_id: str | None = None, source: str | None = None, dashboard: str | None = None, limit: int = 500,
                  db: Session = Depends(get_db)):
    q = db.query(Finding)
    if run_id:
        q = q.filter(Finding.run_id == run_id)
    if source:
        q = q.filter(Finding.source == source)
    if dashboard:
        q = q.filter(Finding.run_id.in_(db.query(Run.run_id).filter(Run.dashboard == dashboard)))
    return [to_schema(r) for r in q.order_by(Finding.created_at, Finding.finding_id).limit(limit).all()]


@router.post("", response_model=list[FindingSchema])
def add_findings(findings: list[FindingSchema], db: Session = Depends(get_db)):
    """Store page-scan findings (axe, detector). Re-posting the same finding_id replaces it."""
    run_ids = {f.run_id for f in findings if f.run_id}
    unknown = run_ids - {r for (r,) in db.query(Run.run_id).filter(Run.run_id.in_(run_ids))}
    if unknown:
        raise HTTPException(422, f"unknown run_id: {', '.join(sorted(unknown))}")
    for f in findings:
        evidence = f.evidence
        if f.issue_type and isinstance(evidence, dict):
            evidence = {"issue_type": f.issue_type, **evidence}
        db.merge(Finding(**{c: getattr(f, c) for c in COLUMNS if c != "evidence"}, evidence=evidence))
    return findings


@router.post("/{finding_id}/recommendation", response_model=Recommendation)
def recommend_for_finding(finding_id: str, db: Session = Depends(get_db)):
    """Ask the recommendation writer for one interface change (H3). Each call is logged as an LLM call."""
    # shortcut: not stored; add a column or table once reviewers need to label recommendations in the UI.
    row = db.get(Finding, finding_id)
    if row is None:
        raise HTTPException(404, "finding not found")
    try:
        return recommend(db, row)
    except (StructuredOutputError, RuntimeError) as exc:
        raise HTTPException(502, detail=f"recommendation writer failed: {exc}") from exc
