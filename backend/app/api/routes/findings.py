"""Findings from every source (agent, ux_agent, axe, detector) for the report and review pages."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Finding
from app.schemas.finding import FindingSchema

router = APIRouter(prefix="/findings", tags=["findings"])
COLUMNS = ("finding_id", "run_id", "source", "category", "severity", "role", "task_id", "page", "element",
           "evidence", "fingerprint", "trace_step_number")


def to_schema(row: Finding) -> FindingSchema:
    data = {c: getattr(row, c) for c in COLUMNS}
    # the table has no issue_type column; producers keep it inside evidence
    issue_type = row.evidence.get("issue_type") if isinstance(row.evidence, dict) else None
    return FindingSchema(**data, issue_type=issue_type)


@router.get("", response_model=list[FindingSchema])
def list_findings(run_id: str | None = None, source: str | None = None, limit: int = 500,
                  db: Session = Depends(get_db)):
    q = db.query(Finding)
    if run_id:
        q = q.filter(Finding.run_id == run_id)
    if source:
        q = q.filter(Finding.source == source)
    return [to_schema(r) for r in q.order_by(Finding.created_at, Finding.finding_id).limit(limit).all()]


@router.post("", response_model=list[FindingSchema])
def add_findings(findings: list[FindingSchema], db: Session = Depends(get_db)):
    """Store page-scan findings (axe, detector). Re-posting the same finding_id replaces it."""
    for f in findings:
        evidence = f.evidence
        if f.issue_type and isinstance(evidence, dict):
            evidence = {"issue_type": f.issue_type, **evidence}
        db.merge(Finding(**{c: getattr(f, c) for c in COLUMNS if c != "evidence"}, evidence=evidence))
    return findings
