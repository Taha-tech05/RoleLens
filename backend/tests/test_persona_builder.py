"""Integration tests for the persona-spec drafting API and its LLM logging."""
import json
from functools import partial

from fastapi.testclient import TestClient

from app.database.connection import session_scope
from app.database.models import LLMCall, Persona, Task
from app.main import app
from app.services.llm.client import LLMClient
from app.services.llm.cost_tracker import CostTracker
from app.services.llm.providers.mock import MockProvider
from app.services.persona_spec_builder.builder import draft_all

FORM = {
    "form_id": "form-t5-1",
    "dashboard": "clinic",
    "role": "patient",
    "audience_description": "Patients with limited health literacy",
    "tasks": ["Book an appointment", "Check a prescription refill"],
    "known_terms": ["appointment", "prescription"],
    "unfamiliar_terms": ["referral", "dosage"],
    "comfort_with_tables": "low",
    "comfort_with_icons": "low",
    "error_tolerance": "low",
    "extra_notes": "Prefer short labels and plain language.",
}

CRAWL = {
    "dashboard": "clinic",
    "role": "patient",
    "start_url": "https://staging.example.org/clinic",
    "page_titles": ["Appointments", "Book Visit"],
    "page_paths": ["/appointments", "/appointments/book"],
    "notable_labels": ["Book appointment", "Confirm booking"],
}


def test_persona_spec_draft_endpoint_logs_calls_without_writes(db, monkeypatch):
    def handler(system, messages):
        payload = system + "\n" + "\n".join(str(m.get("content", "")) for m in messages)
        candidates = CRAWL["page_paths"]
        path = next((p for p in candidates if p in payload), candidates[-1])
        labels = CRAWL["notable_labels"] + CRAWL["page_titles"]
        label = next((t for t in labels if t in payload), labels[-1])
        return json.dumps({
            "constraints": ["Use plain language", "Show one action per screen"],
            "narrative": f"Prefers the {label} step with short instructions",
            "suggested_tasks": [
                {
                    "description": f"Open the {label} page",
                    "expected_outcome": {"type": "url", "value": path},
                    "needs_owner_outcome": False,
                    "rationale": "Outcome is observable in the crawl summary",
                    "owner_confirmation_required": True,
                },
                {
                    "description": f"Find the {label} label",
                    "expected_outcome": {"type": "text", "value": label},
                    "needs_owner_outcome": False,
                    "rationale": "Label comes from the crawl summary",
                    "owner_confirmation_required": True,
                },
            ],
        })

    llm = LLMClient(provider=MockProvider(handler=handler),
                    cost_tracker=CostTracker(pricing={"mock-model": {"input_per_mtok": 2.0,
                                                                     "output_per_mtok": 4.0}}))
    monkeypatch.setattr("app.api.routes.persona_specs.draft_all", partial(draft_all, client=llm))

    response = TestClient(app).post("/persona-specs/draft", json={"form": FORM, "crawl_summary": CRAWL})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["form_id"] == FORM["form_id"]
    assert len(body["llm_call_ids"]) == 2
    assert [d["spec"]["literacy"] for d in body["drafts"]] == ["low", "high"]

    valid_outcomes = set(CRAWL["page_paths"]) | set(CRAWL["notable_labels"]) | set(CRAWL["page_titles"])
    for level, draft in zip(("low", "high"), body["drafts"]):
        spec = draft["spec"]
        assert spec["literacy"] == spec["digital_skill"] == level
        assert spec["role"] == FORM["role"] and spec["dashboard"] == FORM["dashboard"]
        assert spec["confirmed_by_owner"] is False
        assert draft["suggested_tasks"]
        for suggestion in draft["suggested_tasks"]:
            outcome = suggestion["expected_outcome"]
            assert outcome is not None
            assert outcome["type"] in {"url", "text"}
            assert outcome["value"] in valid_outcomes

    with session_scope() as s:
        calls = s.query(LLMCall).filter(LLMCall.component == "persona_spec_builder").all()
        assert len(calls) == 2
        assert {c.call_id for c in calls} == set(body["llm_call_ids"])
        for call in calls:
            assert call.model == "mock-model"
            assert call.tokens_source == "estimated"
            assert call.cost_usd is not None and call.cost_usd > 0
            assert call.latency_ms is not None
        assert s.query(Persona).count() == 0
        assert s.query(Task).count() == 0


def test_persona_spec_draft_rejects_invalid_level(db):
    response = TestClient(app).post("/persona-specs/draft", json={"form": FORM, "levels": ["bogus"]})
    assert response.status_code == 422
