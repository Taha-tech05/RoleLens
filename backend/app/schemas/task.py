"""Task format (owner: Taha). Mirrors the frozen contract in the Team Task Guide 1.2.

``expected_outcome.type`` is ``url | text | db``.  We add ONE documented extension,
``judge``, for outcomes that cannot be checked in code (A5 -> Hasan's LLM judge).
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_core import PydanticCustomError

from app.services.tasks.validation import normalize_expected_outcome


class ExpectedOutcome(BaseModel):
    type: Literal["url", "text", "db", "judge"]
    # url:  "https://host/path" or {"url": ..., "match": exact|path|prefix|regex|ignore_query}
    # text: "Appointment booked" or {"text": ..., "case_sensitive": bool, "regex": bool}
    # db:   {"query_id": "appointment_exists", "params": {"date": "2026-03-12"}}
    # judge:{"criteria": "free text for the LLM judge"}
    value: Any


class Task(BaseModel):
    task_id: str = Field(min_length=1)
    dashboard: str
    role: str
    description: str
    expected_outcome: ExpectedOutcome
    max_steps: int = Field(default=35, ge=1, le=35)  # experiment-wide cap is 35

    @field_validator("expected_outcome", mode="before")
    @classmethod
    def _check_outcome(cls, value):
        try:
            return normalize_expected_outcome(value)
        except ValueError as exc:
            raise PydanticCustomError("invalid_outcome", str(exc)) from exc
