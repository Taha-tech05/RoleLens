"""Adapters between the frozen ``FindingSchema`` contract and the synthesis
dataclass ``Finding``.

The synthesis pipeline operates on :class:`Finding`. Callers that hold the
shared Pydantic :class:`FindingSchema` can use :func:`synthesize_schemas` to run
the full pipeline (validate, fingerprint, dedup, severity, grouping) and get
schema objects back.

Source separation is preserved end to end: ``source`` is copied both ways and
the pipeline's dedup key includes ``source``, so agent and detector findings are
never merged.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.schemas.finding import FindingSchema

from .models import Finding
from .pipeline import synthesize


@dataclass
class SynthesisSchemaResult:
    """Schema-level counterpart of :class:`~.models.SynthesisResult`."""

    findings: list[FindingSchema] = field(default_factory=list)
    groups: dict[str, list[FindingSchema]] = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    source_breakdown: dict = field(default_factory=dict)
    agent_found_count: int = 0
    detector_found_count: int = 0


def _coerce_evidence(value: Any) -> str:
    """Coerce schema evidence into the dataclass's ``evidence: str``.

    ``None`` becomes ``""``; strings pass through unchanged; dict/list values
    are JSON-encoded deterministically; anything else is stringified.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, default=str)
    return str(value)


def to_schema(finding: Finding) -> FindingSchema:
    """Convert a synthesis dataclass into the shared schema."""
    return FindingSchema(
        finding_id=finding.finding_id,
        run_id=finding.run_id or None,
        source=finding.source,
        category=finding.category,
        severity=finding.severity or None,
        role=finding.role or None,
        task_id=finding.task_id or None,
        page=finding.page or None,
        element=finding.element or None,
        evidence=finding.evidence if finding.evidence != "" else None,
        fingerprint=finding.fingerprint or None,
        trace_step_number=finding.trace_step_number,
        issue_type=finding.issue_type or None,
    )


def _issue_type_of(finding: FindingSchema) -> str:
    """The explicit field, else the ``issue_type`` that agent findings carry inside their evidence."""
    if finding.issue_type:
        return finding.issue_type
    if isinstance(finding.evidence, dict):
        return str(finding.evidence.get("issue_type") or "")
    return ""


def from_schema(finding: FindingSchema) -> Finding:
    """Convert a shared schema into the synthesis dataclass.

    Fields absent from the schema (``impact``, ``frequency``,
    ``role_blocking``, ``run_ids``) fall back to their dataclass defaults. A
    pre-existing ``fingerprint`` is preserved; otherwise the pipeline derives
    one from the available fields.
    """
    return Finding(
        finding_id=finding.finding_id,
        run_id=finding.run_id or "",
        source=finding.source,
        category=finding.category,
        severity=finding.severity or "",
        role=finding.role or "",
        task_id=finding.task_id or "",
        page=finding.page or "",
        element=finding.element or "",
        evidence=_coerce_evidence(finding.evidence),
        fingerprint=finding.fingerprint or "",
        trace_step_number=finding.trace_step_number,
        issue_type=_issue_type_of(finding),
    )


def synthesize_schemas(findings: list[FindingSchema]) -> SynthesisSchemaResult:
    """Run the deterministic synthesis pipeline on schema findings.

    Returns schema objects plus the pipeline's counts and source breakdown.
    Input findings are not mutated.
    """
    dataclass_findings = [from_schema(finding) for finding in findings]
    result = synthesize(dataclass_findings)

    return SynthesisSchemaResult(
        findings=[to_schema(finding) for finding in result.findings],
        groups={
            category: [to_schema(finding) for finding in group]
            for category, group in result.groups.items()
        },
        counts=result.counts,
        source_breakdown=result.source_breakdown,
        agent_found_count=result.agent_found_count,
        detector_found_count=result.detector_found_count,
    )
