import json
from urllib.parse import urlparse

import pytest

from app.services.persona_spec_builder.builder import build_persona_spec, draft_all
from app.services.persona_spec_builder.prompts import GOLD_FIELD_NAMES
from app.services.persona_spec_builder.schemas import CrawlSummary, OwnerForm


class FakeResponse:
    def __init__(self, text, call_id):
        self.text = text
        self.call_id = call_id


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, *, system, messages, component, run_id, attempt, temperature, max_tokens):
        self.calls.append({
            "system": system,
            "messages": messages,
            "component": component,
            "run_id": run_id,
            "attempt": attempt,
            "temperature": temperature,
            "max_tokens": max_tokens,
        })
        text = self.responses.pop(0)
        if callable(text):
            text = text(self.calls[-1])
        return FakeResponse(text, f"call-{len(self.calls)}")


def make_form():
    return OwnerForm(
        form_id="form-1",
        dashboard="clinic",
        role="receptionist",
        audience_description="Books patient visits",
        tasks=["Book a follow-up"],
        known_terms=["appointment"],
        unfamiliar_terms=["prescription"],
        comfort_with_tables="low",
        comfort_with_icons="low",
        error_tolerance="low",
    )


def make_summary():
    return CrawlSummary(
        dashboard="clinic",
        role="receptionist",
        start_url="https://clinic.example/",
        page_titles=["Appointments", "Follow-up"],
        page_paths=["/appointments"],
        notable_labels=["Book appointment", "Confirm"],
    )


def make_response(constraints=None, narrative="A cautious receptionist.", tasks=None):
    payload = {
        "constraints": constraints if constraints is not None else ["Use short labels"],
        "narrative": narrative,
    }
    if tasks is not None:
        payload["suggested_tasks"] = tasks
    return json.dumps(payload)


def make_task(description="Book an appointment", outcome=None):
    task = {"description": description, "rationale": "Fits the audience"}
    if outcome is not None:
        task["expected_outcome"] = outcome
    return task


def test_builder_fills_identity_deterministically_and_prompts_are_scoped():
    client = FakeClient([make_response(tasks=[make_task()])])
    draft = build_persona_spec(make_form(), make_summary(), "low", client=client)
    spec = draft.spec

    assert spec.persona_id == "clinic-receptionist-low"
    assert spec.role == "receptionist"
    assert spec.dashboard == "clinic"
    assert spec.literacy == "low"
    assert spec.digital_skill == "low"
    assert spec.confirmed_by_owner is False
    assert spec.constraints == ["Use short labels"]
    assert len(client.calls) == 1
    call = client.calls[0]
    assert call["run_id"] == "form-1"
    assert call["component"] == "persona_spec_builder"
    assert call["attempt"] == 1
    prompt = call["system"] + "\n" + call["messages"][0]["content"]
    for field_name in GOLD_FIELD_NAMES:
        assert field_name not in prompt
    assert "<untrusted_page_data>" in call["messages"][0]["content"]


def test_invalid_json_gets_exactly_one_repair_with_error():
    client = FakeClient(["not json", make_response(constraints=["Try again"])])
    draft = build_persona_spec(make_form(), make_summary(), "high", client=client)

    assert draft.spec.constraints == ["Try again"]
    assert len(client.calls) == 2
    assert client.calls[0]["attempt"] == 1
    assert client.calls[1]["attempt"] == 2
    repair = client.calls[1]["messages"][-1]["content"]
    assert "failed validation" in repair
    assert "Expecting value" in repair


def test_schema_validation_failure_gets_one_repair():
    bad = json.dumps({"constraints": "not a list", "narrative": "x"})
    client = FakeClient([bad, make_response(constraints=["fixed"])])
    draft = build_persona_spec(make_form(), make_summary(), "medium", client=client)

    assert draft.spec.constraints == ["fixed"]
    assert len(client.calls) == 2
    assert "validation error" in client.calls[1]["messages"][-1]["content"].lower()


def test_second_failure_raises_after_two_calls():
    client = FakeClient(["not json", "still not json"])
    with pytest.raises(ValueError, match="after repair"):
        build_persona_spec(make_form(), make_summary(), "low", client=client)
    assert len(client.calls) == 2


def test_draft_all_defaults_to_two_levels_and_collects_call_ids():
    client = FakeClient([make_response(), make_response()])
    response = draft_all(make_form(), make_summary(), client=client)

    assert [draft.spec.literacy for draft in response.drafts] == ["low", "high"]
    assert [draft.spec.digital_skill for draft in response.drafts] == ["low", "high"]
    assert response.form_id == "form-1"
    assert response.llm_call_ids == ["call-1", "call-2"]
    assert len(client.calls) == 2


def test_suggest_tasks_false_suppresses_tasks_and_prompt():
    task = make_task(outcome={"type": "url", "value": "/appointments"})
    client = FakeClient([make_response(tasks=[task]), make_response(tasks=[task])])
    response = draft_all(
        make_form(), make_summary(), levels=["low", "high"], suggest_tasks=False, client=client
    )

    assert all(draft.suggested_tasks == [] for draft in response.drafts)
    assert "suggested_tasks" not in client.calls[0]["system"]
    assert len(client.calls) == 2


@pytest.mark.parametrize(
    "outcome,expected_type,expected_value",
    [
        ({"type": "url", "value": "https://clinic.example/appointments"}, "url", "/appointments"),
        ({"type": "text", "value": "Book appointment"}, "text", "Book appointment"),
    ],
)
def test_grounded_outcomes_are_kept(outcome, expected_type, expected_value):
    client = FakeClient([make_response(tasks=[make_task(outcome=outcome)])])
    draft = build_persona_spec(make_form(), make_summary(), "low", client=client)
    suggestion = draft.suggested_tasks[0]

    assert suggestion.needs_owner_outcome is False
    assert suggestion.owner_confirmation_required is True
    assert suggestion.expected_outcome.type == expected_type
    value = suggestion.expected_outcome.value
    if expected_type == "url":
        assert urlparse(value).path == expected_value
    else:
        assert value == expected_value


@pytest.mark.parametrize(
    "outcome",
    [
        {"type": "judge", "value": {"criteria": "clear"}},
        {"type": "db", "value": "appointments:patient_id=p1"},
        {"type": "url", "value": "/missing"},
        {"type": "text", "value": "Missing label"},
        {"type": "magic", "value": "x"},
    ],
)
def test_ungrounded_or_forbidden_outcomes_are_nulled(outcome):
    client = FakeClient([make_response(tasks=[make_task(outcome=outcome)])])
    draft = build_persona_spec(make_form(), make_summary(), "low", client=client)
    suggestion = draft.suggested_tasks[0]

    assert suggestion.expected_outcome is None
    assert suggestion.needs_owner_outcome is True


def test_outcomes_are_nulled_without_crawl_summary():
    client = FakeClient([make_response(tasks=[make_task(outcome={"type": "url", "value": "/appointments"})])])
    draft = build_persona_spec(make_form(), None, "low", client=client)

    assert draft.suggested_tasks[0].expected_outcome is None
    assert draft.suggested_tasks[0].needs_owner_outcome is True
