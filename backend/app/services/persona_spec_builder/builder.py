"""Deterministic persona spec drafting around a single constrained model call per level (T5)."""
from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field, ValidationError

from app.schemas.persona import Level, PersonaSpec
from app.schemas.task import ExpectedOutcome
from app.services.tasks.validation import normalize_expected_outcome

from .prompts import build_repair_message, build_system_prompt, build_user_prompt
from .schemas import CrawlSummary, DraftResponse, OwnerForm, PersonaDraft, TaskSuggestion

COMPONENT = "persona_spec_builder"
MAX_ATTEMPTS = 2
TEMPERATURE = 0.0
MAX_TOKENS = 1600
GENERATED_OUTCOME_TYPES = frozenset({"url", "text"})


class _GeneratedTask(BaseModel):
    description: str = Field(min_length=1)
    expected_outcome: Any = None
    rationale: str = ""


class _LLMOutput(BaseModel):
    constraints: list[str] = Field(default_factory=list)
    narrative: str = ""
    suggested_tasks: list[_GeneratedTask] = Field(default_factory=list)


def _default_client() -> Any:
    from app.services.llm.client import LLMClient

    return LLMClient()


def _parse_output(text: Any) -> _LLMOutput:
    if not isinstance(text, str):
        raise ValueError("model response text must be a string")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3].rstrip()
    data = json.loads(cleaned)
    return _LLMOutput.model_validate(data)


def _request_output(
    form: OwnerForm,
    crawl_summary: CrawlSummary | None,
    level: Level,
    suggest_tasks: bool,
    client: Any,
) -> tuple[_LLMOutput, list[str]]:
    system = build_system_prompt(level, suggest_tasks)
    messages = [{"role": "user", "content": build_user_prompt(form, crawl_summary, level, suggest_tasks)}]
    call_ids: list[str] = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = client.complete(
            system=system,
            messages=messages,
            component=COMPONENT,
            run_id=form.form_id,
            attempt=attempt,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
        )
        call_ids.append(str(response.call_id))
        try:
            return _parse_output(response.text), call_ids
        except (ValueError, ValidationError) as exc:
            if attempt == MAX_ATTEMPTS:
                raise ValueError(f"persona spec draft failed after repair: {exc}") from exc
            messages.append({"role": "user", "content": build_repair_message(exc)})
    raise ValueError("persona spec draft failed")


def _url_path(value: Any) -> str | None:
    if isinstance(value, dict):
        if value.get("match") == "regex":
            return None
        raw = value.get("url")
    else:
        raw = value
    if not isinstance(raw, str) or not raw.strip():
        return None
    path = urlparse(raw.strip()).path
    if not path:
        return None
    return path if path.startswith("/") else f"/{path}"


def _text_value(value: Any) -> str | None:
    if isinstance(value, dict):
        if value.get("regex"):
            return None
        value = value.get("text")
    if not isinstance(value, str) or not value.strip():
        return None
    return value


def _validate_generated_outcome(raw: Any, crawl_summary: CrawlSummary | None) -> ExpectedOutcome | None:
    if raw is None:
        return None
    try:
        normalized = normalize_expected_outcome(raw)
    except (TypeError, ValueError):
        return None
    outcome_type = normalized.get("type")
    if outcome_type not in GENERATED_OUTCOME_TYPES or crawl_summary is None:
        return None
    value = normalized.get("value")
    if outcome_type == "url":
        path = _url_path(value)
        if path is None or path not in crawl_summary.page_paths:
            return None
    else:
        text = _text_value(value)
        known_text = set(crawl_summary.notable_labels) | set(crawl_summary.page_titles)
        if text is None or text not in known_text:
            return None
    return ExpectedOutcome(type=outcome_type, value=value)


def _build_with_calls(
    form: OwnerForm,
    crawl_summary: CrawlSummary | None,
    level: Level,
    suggest_tasks: bool,
    client: Any,
) -> tuple[PersonaDraft, list[str]]:
    output, call_ids = _request_output(form, crawl_summary, level, suggest_tasks, client)
    spec = PersonaSpec(
        persona_id=f"{form.dashboard}-{form.role}-{level}",
        role=form.role,
        dashboard=form.dashboard,
        literacy=level,
        digital_skill=level,
        constraints=output.constraints,
        narrative=output.narrative,
        confirmed_by_owner=False,
    )
    suggestions: list[TaskSuggestion] = []
    if suggest_tasks:
        for task in output.suggested_tasks:
            outcome = _validate_generated_outcome(task.expected_outcome, crawl_summary)
            suggestions.append(
                TaskSuggestion(
                    description=task.description,
                    expected_outcome=outcome,
                    needs_owner_outcome=outcome is None,
                    rationale=task.rationale,
                    owner_confirmation_required=True,
                )
            )
    return PersonaDraft(spec=spec, suggested_tasks=suggestions), call_ids


def build_persona_spec(
    form: OwnerForm,
    crawl_summary: CrawlSummary | None,
    level: Level,
    client: Any = None,
) -> PersonaDraft:
    active_client = client if client is not None else _default_client()
    draft, _ = _build_with_calls(form, crawl_summary, level, True, active_client)
    return draft


def draft_all(
    form: OwnerForm,
    crawl_summary: CrawlSummary | None = None,
    levels: list[Level] | None = None,
    suggest_tasks: bool = True,
    client: Any = None,
) -> DraftResponse:
    active_client = client if client is not None else _default_client()
    selected_levels = levels if levels is not None else ["low", "high"]
    drafts: list[PersonaDraft] = []
    call_ids: list[str] = []
    for level in selected_levels:
        draft, level_call_ids = _build_with_calls(form, crawl_summary, level, suggest_tasks, active_client)
        drafts.append(draft)
        call_ids.extend(level_call_ids)
    return DraftResponse(form_id=form.form_id, drafts=drafts, llm_call_ids=call_ids)
