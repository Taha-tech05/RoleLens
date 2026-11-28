"""Builder: parsing, repair loop, grounding -> FindingSchema conversion."""
from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from app.services.synthesis.fingerprint import make_fingerprint
from app.services.ux_agent.builder import UXAgentError, critique
from app.services.ux_agent.embedder import get_embedder
from app.services.ux_agent.kb_loader import load_kb
from app.services.ux_agent.schemas import CritiqueRequest, ElementView, RetrievedChunk

VALID_PAYLOAD = {
    "findings": [
        {
            "heuristic": "N2",
            "issue_type": "jargon",
            "element": "e1",
            "evidence": "The button label uses unexplained jargon.",
            "severity": "medium",
            "cited_chunk_ids": ["N2-01"],
        }
    ]
}


@dataclass
class _Response:
    text: str
    call_id: str


class FakeClient:
    """Returns queued replies and records every ``complete`` call."""

    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls: list[dict] = []

    def complete(self, **kwargs):
        self.calls.append(kwargs)
        text = self.replies.pop(0)
        return _Response(text=text, call_id=f"call-{len(self.calls)}")


def _retrieval() -> list[RetrievedChunk]:
    chunk = next(chunk for chunk in load_kb() if chunk.chunk_id == "N2-01")
    return [RetrievedChunk(**chunk.model_dump(), score=1.0, rank=1)]


def _request() -> CritiqueRequest:
    return CritiqueRequest(
        dashboard="dashboard_a",
        role="clinician",
        task_description="Book an appointment",
        page_url="http://localhost/dashboard-a",
        visible_text="Book appointment",
        elements=[ElementView(id="e1", role="button", visible_text="Book appointment")],
        task_id="task-1",
        run_id="run-1",
        top_k=5,
    )


def _critique(client: FakeClient):
    return critique(
        _request(),
        client=client,
        embedder=get_embedder(),
        retrieval=_retrieval(),
        image_skipped=True,
    )


def test_valid_json_produces_one_grounded_finding():
    client = FakeClient([json.dumps(VALID_PAYLOAD)])
    response = _critique(client)

    assert len(client.calls) == 1
    assert response.llm_call_ids == ["call-1"]
    assert len(response.findings) == 1
    finding = response.findings[0]
    assert finding.source == "ux_agent"
    assert finding.category == "usability"
    assert finding.issue_type == "n2:jargon"
    assert finding.fingerprint == make_fingerprint(
        "clinician", "task-1", "http://localhost/dashboard-a", "e1", "n2:jargon"
    )
    assert response.counts["image_skipped"] is True


def test_code_fenced_json_is_parsed():
    fenced = "```json\n" + json.dumps(VALID_PAYLOAD) + "\n```"
    response = _critique(FakeClient([fenced]))
    assert len(response.findings) == 1


def test_first_invalid_then_valid_triggers_exactly_two_calls():
    client = FakeClient(["not json at all", json.dumps(VALID_PAYLOAD)])
    response = _critique(client)
    assert len(client.calls) == 2
    assert len(response.llm_call_ids) == 2
    assert len(response.findings) == 1


def test_two_invalid_responses_raise_with_both_call_ids():
    client = FakeClient(["not json", "still not json"])
    with pytest.raises(UXAgentError) as excinfo:
        _critique(client)
    assert len(client.calls) == 2
    assert excinfo.value.call_ids == ["call-1", "call-2"]
