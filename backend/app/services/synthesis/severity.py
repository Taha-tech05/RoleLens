from __future__ import annotations

from typing import Optional

from .models import Finding

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}

# Used only when a finding arrives with neither a severity nor an impact. Keys are agent trace effects.
ISSUE_TYPE_IMPACT = {"abandon": 3, "failed": 2, "backtrack": 2, "reported": 2, "confusion": 1}
CATEGORY_IMPACT = {"functional": 2, "accessibility": 2, "usability": 2}


def _validate_level(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer in 1..3, got {value!r}")
    if value < 1 or value > 3:
        raise ValueError(f"{name} must be in 1..3, got {value!r}")


def compute_severity(impact: int, frequency: int, role_blocking: bool) -> str:
    _validate_level(impact, "impact")
    _validate_level(frequency, "frequency")
    score = impact * 2 + frequency + (3 if role_blocking else 0)
    if score <= 4:
        return "low"
    if score <= 7:
        return "medium"
    if score <= 9:
        return "high"
    return "critical"


def severity_rank(severity: Optional[str]) -> int:
    if severity is None:
        return -1
    return SEVERITY_ORDER.get(str(severity).strip().lower(), -1)


def derive_severity(finding: Finding, run_count: int) -> str:
    """Severity from the issue type (or category) and the number of runs that showed the issue."""
    impact = finding.impact
    if impact is None:
        issue_type = (finding.issue_type or "").strip().lower()
        impact = ISSUE_TYPE_IMPACT.get(issue_type, CATEGORY_IMPACT[finding.category])
    frequency = finding.frequency
    if frequency is None:
        frequency = min(3, max(1, run_count))
    return compute_severity(impact, frequency, finding.role_blocking)


def apply_severity(finding: Finding) -> Finding:
    if finding.impact is not None and finding.frequency is not None:
        finding.severity = compute_severity(
            finding.impact, finding.frequency, finding.role_blocking
        )
    return finding
