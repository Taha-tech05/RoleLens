"""Pydantic contracts for the T6 UX agent (local to the service)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.finding import FindingSchema

Heuristic = Literal["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8", "N9", "N10"]
ChunkKind = Literal["definition", "good_example", "bad_example", "dashboard_example"]
Severity = Literal["low", "medium", "high", "critical"]


class KBChunk(BaseModel):
    chunk_id: str = Field(pattern=r"^N(?:[1-9]|10)-\d{2}$")
    heuristic: Heuristic
    heuristic_title: str
    kind: ChunkKind
    text: str = Field(min_length=20, max_length=600)
    dashboard: str | None = None
    tags: list[str] = Field(default_factory=list)


class KBFile(BaseModel):
    version: str
    source: str
    language: str = "en"
    chunks: list[KBChunk] = Field(default_factory=list)


class RetrievedChunk(KBChunk):
    score: float
    rank: int


class ElementView(BaseModel):
    id: str
    role: str = "element"
    visible_text: str = ""


class CritiqueRequest(BaseModel):
    dashboard: str
    role: str
    task_description: str
    page_url: str
    visible_text: str = ""
    elements: list[ElementView] = Field(default_factory=list)
    task_id: str | None = None
    screenshot_path: str | None = None
    run_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class UXFindingDraft(BaseModel):
    heuristic: Heuristic
    issue_type: str = Field(pattern=r"^[a-z0-9-]{2,40}$")
    element: str = Field(min_length=1, max_length=200)
    evidence: str = Field(min_length=1, max_length=1200)
    severity: Severity | None = None
    cited_chunk_ids: list[str] = Field(min_length=1)


class GroundingIssue(BaseModel):
    reason: Literal[
        "no_citation",
        "unknown_chunk_id",
        "partially_ungrounded",
        "heuristic_mismatch",
        "duplicate_citation",
        "element_not_found",
        "over_cap",
    ]
    raw: dict[str, Any]
    finding_id: str | None = None


class UXCritiqueResponse(BaseModel):
    findings: list[FindingSchema] = Field(default_factory=list)
    dropped: list[GroundingIssue] = Field(default_factory=list)
    flagged: list[GroundingIssue] = Field(default_factory=list)
    retrieval: list[RetrievedChunk] = Field(default_factory=list)
    counts: dict[str, Any] = Field(default_factory=dict)
    llm_call_ids: list[str] = Field(default_factory=list)
