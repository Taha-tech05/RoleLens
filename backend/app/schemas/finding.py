"""Finding (owner: Taha). We only create source='agent' findings."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class FindingSchema(BaseModel):
    finding_id: str
    run_id: str | None = None
    source: Literal["agent", "ux_agent", "axe", "detector"]
    category: Literal["usability", "accessibility", "functional"] = "usability"
    severity: str | None = None
    role: str | None = None
    task_id: str | None = None
    page: str | None = None
    element: str | None = None
    evidence: Any = None
    fingerprint: str | None = None
    trace_step_number: int | None = None
    issue_type: str | None = None
