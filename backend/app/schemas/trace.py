"""Trace step (owner: Ali). Shared fields: run_id, condition, step, action, target_id,
screenshot_path, reasoning, reported_issue, timestamp. Others are additive."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TraceStep(BaseModel):
    run_id: str
    condition: str
    step: int
    action: str
    target_id: str | None = None
    screenshot_path: str | None = None
    reasoning: str | None = None
    reported_issue: str | None = None
    timestamp: datetime
    # additive
    action_input: Any = None
    observation: dict | None = None
    screenshot_before_path: str | None = None
    validation: dict | None = None
    execution: dict | None = None
    effects: list[str] = Field(default_factory=list)
    page_url: str | None = None
    target_text: str | None = None
    target_descriptor: str | None = None
