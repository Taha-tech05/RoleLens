"""Review label (owner: Hasan) + planted-issue label (Taha+Hasan; read ONLY after the parameter freeze)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ReviewLabel(BaseModel):
    finding_id: str = Field(min_length=1)
    reviewer: str = Field(min_length=1)
    verdict: Literal["valid", "false_positive", "resolved"]
    note: str = ""


class PlantedIssueLabel(BaseModel):
    issue_id: str
    dashboard: str
    role: str
    page: str
    element: str
    type: str
    flag_name: str | None = None
    expected_effect: str | None = None
    target_component: str | None = None
