import sys
from pathlib import Path

import pytest

_BACKEND_ROOT = Path(__file__).resolve().parents[4]
_SERVICES_ROOT = Path(__file__).resolve().parents[2]
for _path in (_BACKEND_ROOT, _SERVICES_ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from app.schemas.finding import FindingSchema
from synthesis.models import Finding
from synthesis.adapters import (
    SynthesisSchemaResult,
    from_schema,
    synthesize_schemas,
    to_schema,
)


def make_finding(
    finding_id="f1",
    run_id="r1",
    source="agent",
    category="usability",
    severity="high",
    role="doctor",
    task_id="t1",
    page="/home",
    element="book-button",
    evidence="evidence",
    issue_type="dead-control",
    impact=2,
    frequency=2,
    role_blocking=False,
    fingerprint="",
    run_ids=None,
    trace_step_number=None,
):
    return Finding(
        finding_id=finding_id,
        run_id=run_id,
        source=source,
        category=category,
        severity=severity,
        role=role,
        task_id=task_id,
        page=page,
        element=element,
        evidence=evidence,
        issue_type=issue_type,
        impact=impact,
        frequency=frequency,
        role_blocking=role_blocking,
        fingerprint=fingerprint,
        run_ids=list(run_ids) if run_ids is not None else [],
        trace_step_number=trace_step_number,
    )


def make_schema(
    finding_id="f1",
    run_id="r1",
    source="agent",
    category="usability",
    severity="high",
    role="doctor",
    task_id="t1",
    page="/home",
    element="book-button",
    evidence="evidence",
    fingerprint=None,
    trace_step_number=None,
):
    return FindingSchema(
        finding_id=finding_id,
        run_id=run_id,
        source=source,
        category=category,
        severity=severity,
        role=role,
        task_id=task_id,
        page=page,
        element=element,
        evidence=evidence,
        fingerprint=fingerprint,
        trace_step_number=trace_step_number,
    )


def test_to_schema_maps_fields():
    finding = make_finding(trace_step_number=3)
    schema = to_schema(finding)
    assert isinstance(schema, FindingSchema)
    assert schema.finding_id == finding.finding_id
    assert schema.run_id == finding.run_id
    assert schema.source == finding.source
    assert schema.category == finding.category
    assert schema.severity == finding.severity
    assert schema.role == finding.role
    assert schema.task_id == finding.task_id
    assert schema.page == finding.page
    assert schema.element == finding.element
    assert schema.evidence == finding.evidence
    assert schema.trace_step_number == 3


def test_from_schema_fills_defaults_for_missing_optional_fields():
    finding = from_schema(
        FindingSchema(finding_id="f1", source="agent")
    )
    assert finding.finding_id == "f1"
    assert finding.source == "agent"
    assert finding.run_id == ""
    assert finding.category == "usability"
    assert finding.severity == ""
    assert finding.role == ""
    assert finding.task_id == ""
    assert finding.page == ""
    assert finding.element == ""
    assert finding.evidence == ""
    assert finding.fingerprint == ""
    assert finding.trace_step_number is None


def test_dataclass_round_trip_preserves_core_fields():
    original = make_finding(trace_step_number=2)
    restored = from_schema(to_schema(original))
    assert restored.finding_id == original.finding_id
    assert restored.run_id == original.run_id
    assert restored.source == original.source
    assert restored.category == original.category
    assert restored.severity == original.severity
    assert restored.role == original.role
    assert restored.task_id == original.task_id
    assert restored.page == original.page
    assert restored.element == original.element
    assert restored.evidence == original.evidence
    assert restored.trace_step_number == original.trace_step_number


def test_schema_round_trip_preserves_contract_fields():
    original = make_schema(trace_step_number=4)
    restored = to_schema(from_schema(original))
    assert restored.model_dump() == original.model_dump()


def test_round_trip_handles_none_optional_fields():
    original = FindingSchema(
        finding_id="f1",
        source="axe",
        run_id=None,
        severity=None,
        role=None,
        task_id=None,
        page=None,
        element=None,
        evidence=None,
        fingerprint=None,
        trace_step_number=None,
    )
    restored = to_schema(from_schema(original))
    assert restored.model_dump() == original.model_dump()


@pytest.mark.parametrize(
    "raw, expected",
    [
        (None, ""),
        ("plain text", "plain text"),
        ({"element": "button", "detail": "dead"}, '{"detail": "dead", "element": "button"}'),
        (["a", "b"], '["a", "b"]'),
        (42, "42"),
    ],
)
def test_from_schema_evidence_coercion(raw, expected):
    finding = from_schema(
        FindingSchema(finding_id="f1", source="agent", evidence=raw)
    )
    assert finding.evidence == expected


def test_to_schema_maps_empty_evidence_to_none():
    assert to_schema(make_finding(evidence="")).evidence is None


@pytest.mark.parametrize("source", ["agent", "ux_agent", "axe", "detector"])
def test_source_is_preserved_both_ways(source):
    finding = make_finding(source=source)
    assert to_schema(finding).source == source
    assert from_schema(make_schema(source=source)).source == source


def test_synthesize_schemas_end_to_end():
    schemas = [
        make_schema(finding_id="a", run_id="r1", source="agent", fingerprint="shared"),
        make_schema(finding_id="b", run_id="r2", source="axe", fingerprint="shared"),
    ]
    result = synthesize_schemas(schemas)

    assert isinstance(result, SynthesisSchemaResult)
    assert all(isinstance(finding, FindingSchema) for finding in result.findings)
    assert set(result.groups) == {"usability", "accessibility", "functional"}
    assert result.counts["total"] == len(result.findings)


def test_synthesize_schemas_merges_duplicates_across_runs_same_source():
    schemas = [
        make_schema(finding_id="a", run_id="r1", source="agent", fingerprint="same"),
        make_schema(finding_id="b", run_id="r2", source="agent", fingerprint="same"),
    ]
    result = synthesize_schemas(schemas)
    assert len(result.findings) == 1
    assert result.findings[0].source == "agent"
    assert result.findings[0].fingerprint == "same"
    assert result.counts["by_source"]["agent"] == 1


def test_synthesize_schemas_merges_duplicates_without_explicit_fingerprint():
    first = make_schema(finding_id="a", run_id="r1", source="agent")
    second = make_schema(finding_id="b", run_id="r2", source="agent")
    result = synthesize_schemas([first, second])
    assert len(result.findings) == 1
    # without an issue type, a digest of the evidence identifies the problem
    assert result.findings[0].fingerprint.startswith(
        "doctor|t1|home|book-button|unspecified-"
    )


def test_synthesize_schemas_keeps_agent_and_detector_separate():
    schemas = [
        make_schema(finding_id="a", run_id="r1", source="agent", fingerprint="same"),
        make_schema(finding_id="b", run_id="r1", source="axe", fingerprint="same"),
        make_schema(finding_id="c", run_id="r1", source="detector", fingerprint="same"),
    ]
    result = synthesize_schemas(schemas)
    assert len(result.findings) == 3
    assert {finding.source for finding in result.findings} == {
        "agent",
        "axe",
        "detector",
    }


def test_synthesize_schemas_counts_agent_vs_detector():
    schemas = [
        make_schema(finding_id="a1", run_id="r1", source="agent", fingerprint="shared"),
        make_schema(finding_id="a2", run_id="r2", source="agent", fingerprint="shared"),
        make_schema(finding_id="x1", run_id="r1", source="axe", fingerprint="axe-fp"),
        make_schema(finding_id="d1", run_id="r1", source="detector", fingerprint="det-fp"),
        make_schema(finding_id="u1", run_id="r1", source="ux_agent", fingerprint="ux-fp"),
    ]
    result = synthesize_schemas(schemas)

    assert result.agent_found_count == 1
    assert result.detector_found_count == 2
    assert result.source_breakdown == {
        "agent": 1,
        "ux_agent": 1,
        "axe": 1,
        "detector": 1,
    }
    assert result.counts["by_source"] == result.source_breakdown


def test_synthesize_schemas_preserves_trace_step_number():
    schemas = [
        make_schema(
            finding_id="a",
            run_id="r1",
            source="agent",
            fingerprint="same",
            trace_step_number=5,
        ),
    ]
    result = synthesize_schemas(schemas)
    assert result.findings[0].trace_step_number == 5


def test_synthesize_schemas_empty_input():
    result = synthesize_schemas([])
    assert result.findings == []
    assert result.groups == {
        "usability": [],
        "accessibility": [],
        "functional": [],
    }
    assert result.counts["total"] == 0
    assert result.agent_found_count == 0
    assert result.detector_found_count == 0


def test_synthesize_schemas_does_not_mutate_input():
    schema = make_schema(fingerprint=None)
    synthesize_schemas([schema])
    assert schema.fingerprint is None
