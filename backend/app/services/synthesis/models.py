from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

SOURCE_VALUES = ("agent", "ux_agent", "axe", "detector")
CATEGORY_VALUES = ("usability", "accessibility", "functional")
SEVERITY_VALUES = ("low", "medium", "high", "critical")


@dataclass
class Finding:
    finding_id: str
    run_id: str
    source: str
    category: str
    severity: str
    role: str
    task_id: str
    page: str
    element: str
    evidence: str = ""
    fingerprint: str = ""
    issue_type: str = ""
    impact: Optional[int] = None
    frequency: Optional[int] = None
    role_blocking: bool = False
    run_ids: list[str] = field(default_factory=list)
    trace_step_number: Optional[int] = None
    severity_derived: bool = False  # set by the pipeline


@dataclass
class SynthesisResult:
    findings: list[Finding] = field(default_factory=list)
    groups: dict[str, list[Finding]] = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    source_breakdown: dict = field(default_factory=dict)
    agent_found_count: int = 0
    detector_found_count: int = 0


def _validate_level(value: Optional[int], name: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer in 1..3, got {value!r}")
    if value < 1 or value > 3:
        raise ValueError(f"{name} must be in 1..3, got {value!r}")


def validate_finding(finding: Finding) -> None:
    if not isinstance(finding, Finding):
        raise ValueError("finding must be a Finding instance")
    if not finding.finding_id:
        raise ValueError("finding_id must be non-empty")
    if not finding.run_id:
        raise ValueError("run_id must be non-empty")
    if finding.source not in SOURCE_VALUES:
        raise ValueError(f"invalid source {finding.source!r}; expected one of {SOURCE_VALUES}")
    if finding.category not in CATEGORY_VALUES:
        raise ValueError(f"invalid category {finding.category!r}; expected one of {CATEGORY_VALUES}")
    if finding.severity and finding.severity not in SEVERITY_VALUES:
        raise ValueError(f"invalid severity {finding.severity!r}; expected one of {SEVERITY_VALUES}")
    _validate_level(finding.impact, "impact")
    _validate_level(finding.frequency, "frequency")
