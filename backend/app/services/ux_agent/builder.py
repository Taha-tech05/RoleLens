"""Retrieval + VLM critique + Pydantic validation + groundedness (T6)."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.database.connection import session_scope
from app.schemas.finding import FindingSchema
from app.services.llm.client import LLMClient
from app.services.synthesis.fingerprint import make_fingerprint

from .embedder import Embedder, get_embedder
from .grounding import check_groundedness
from .kb_loader import heuristic_title
from .prompts import build_repair_message, build_system_prompt, build_user_prompt
from .retrieval import retrieve_for_request
from .schemas import CritiqueRequest, RetrievedChunk, UXCritiqueResponse, UXFindingDraft
from .screenshot import prepare_image, resolve_screenshot_path

COMPONENT = "ux_agent"
MAX_ATTEMPTS = 2
TEMPERATURE = 0.0
MAX_TOKENS = 2000


class UXAgentError(RuntimeError):
    def __init__(self, message: str, call_ids: list[str] | None = None):
        super().__init__(message)
        self.call_ids = list(call_ids or [])


class _LLMOutput(BaseModel):
    findings: list[UXFindingDraft] = Field(default_factory=list)


def _default_client() -> Any:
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
    if not isinstance(data, dict):
        raise ValueError("model response must be a JSON object")
    return _LLMOutput.model_validate(data)


def _request_output(
    request: CritiqueRequest,
    retrieval: list[RetrievedChunk],
    client: Any,
    image_bytes: bytes | None,
) -> tuple[_LLMOutput, list[str]]:
    system = build_system_prompt()
    messages = [{"role": "user", "content": build_user_prompt(request, retrieval)}]
    call_ids: list[str] = []
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = client.complete(
            system=system,
            messages=messages,
            component=COMPONENT,
            run_id=request.run_id,
            attempt=attempt,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            images=[image_bytes] if image_bytes else None,
        )
        call_ids.append(str(response.call_id))
        try:
            return _parse_output(response.text), call_ids
        except (ValueError, ValidationError) as exc:
            if attempt == MAX_ATTEMPTS:
                raise UXAgentError(f"ux agent critique failed after repair: {exc}", call_ids) from exc
            messages.append({"role": "user", "content": build_repair_message(exc)})
    raise UXAgentError("ux agent critique failed", call_ids)


def _finding_id(request: CritiqueRequest, draft: UXFindingDraft, issue_type: str) -> str:
    seed = "|".join(
        [request.run_id or "no-run", request.page_url, draft.element, issue_type, draft.evidence]
    )
    return "ux-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:16]


def _to_finding(
    draft: UXFindingDraft,
    request: CritiqueRequest,
    retrieval: list[RetrievedChunk],
    call_id: str,
) -> FindingSchema:
    title = heuristic_title(draft.heuristic)
    issue_type = f"{draft.heuristic.lower()}:{draft.issue_type}"
    evidence = {
        "description": draft.evidence,
        "heuristic": draft.heuristic,
        "heuristic_title": title,
        "cited_chunk_ids": list(draft.cited_chunk_ids),
        "retrieved_chunk_ids": [chunk.chunk_id for chunk in retrieval],
        "screenshot_path": request.screenshot_path,
        "model_call_id": call_id,
    }
    return FindingSchema(
        finding_id=_finding_id(request, draft, issue_type),
        run_id=request.run_id,
        source="ux_agent",
        category="usability",
        severity=draft.severity,
        role=request.role,
        task_id=request.task_id,
        page=request.page_url,
        element=draft.element,
        evidence=evidence,
        fingerprint=make_fingerprint(request.role, request.task_id, request.page_url, draft.element, issue_type),
        issue_type=issue_type,
    )


def critique(
    request: CritiqueRequest,
    client: Any = None,
    embedder: Embedder | None = None,
    retrieval: list[RetrievedChunk] | None = None,
    session: Any = None,
    image_bytes: bytes | None = None,
    image_skipped: bool | None = None,
    image_skip_reason: str | None = None,
) -> UXCritiqueResponse:
    active_client = client if client is not None else _default_client()
    active_embedder = embedder or get_embedder()

    if retrieval is None:
        if session is not None:
            retrieval = retrieve_for_request(session, request, active_embedder)
        else:
            with session_scope() as scoped:
                retrieval = retrieve_for_request(scoped, request, active_embedder)

    if image_bytes is None and image_skipped is None:
        if request.screenshot_path:
            image_bytes, image_skipped, image_skip_reason = prepare_image(
                resolve_screenshot_path(request.screenshot_path)
            )
        else:
            image_skipped, image_skip_reason = True, "no_screenshot"
    if image_skipped is None:
        image_skipped = image_bytes is None

    output, call_ids = _request_output(request, retrieval, active_client, image_bytes)
    ground = check_groundedness(output.findings, retrieval, {element.id for element in request.elements})
    findings = [
        _to_finding(draft, request, retrieval, call_ids[-1] if call_ids else "")
        for draft in ground.kept
    ]
    counts = dict(ground.counts)
    counts.update(
        {
            "retrieval": len(retrieval),
            "image_skipped": bool(image_skipped),
            "image_skip_reason": image_skip_reason,
        }
    )
    return UXCritiqueResponse(
        findings=findings,
        dropped=ground.dropped,
        flagged=ground.flagged,
        retrieval=retrieval,
        counts=counts,
        llm_call_ids=call_ids,
    )
