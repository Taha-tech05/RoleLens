"""Outcome checker response (A5 8.3)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class OutcomeResult(BaseModel):
    success: bool
    outcome_type: Literal["url", "text", "db", "judge"]
    verification_method: str            # e.g. url_exact, text_contains, db_query:<id>, llm_judge
    evidence: dict[str, Any] = Field(default_factory=dict)
    actual_value: Any = None
    expected_value: Any = None
    judge_based: bool = False
    reason: str = ""
