"""Local schemas for the persona spec drafting service (T5)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.persona import Level, PersonaSpec
from app.schemas.task import ExpectedOutcome


class OwnerForm(BaseModel):
    form_id: str
    dashboard: str
    role: str
    audience_description: str
    tasks: list[str]
    known_terms: list[str]
    unfamiliar_terms: list[str]
    comfort_with_tables: Level
    comfort_with_icons: Level
    error_tolerance: Level
    extra_notes: str = ""


class CrawlSummary(BaseModel):
    dashboard: str
    role: str
    start_url: str
    page_titles: list[str]
    page_paths: list[str]
    notable_labels: list[str]
    task_descriptions: list[str] = Field(default_factory=list)


class TaskSuggestion(BaseModel):
    description: str
    expected_outcome: ExpectedOutcome | None = None
    needs_owner_outcome: bool = True
    rationale: str = ""
    owner_confirmation_required: bool = True


class PersonaDraft(BaseModel):
    spec: PersonaSpec
    suggested_tasks: list[TaskSuggestion] = Field(default_factory=list)


class DraftResponse(BaseModel):
    form_id: str
    drafts: list[PersonaDraft]
    llm_call_ids: list[str]


class TaskGold(BaseModel):
    description_hint: str
    label: Literal["confirm", "reject"]


class GoldFields(BaseModel):
    constraints: list[str]
    narrative_theme: Literal["low_literacy", "low_digital_skill", "mixed", "none"]
    suggested_tasks: list[TaskGold]


class SyntheticOwnerForm(BaseModel):
    form: OwnerForm
    gold: GoldFields
