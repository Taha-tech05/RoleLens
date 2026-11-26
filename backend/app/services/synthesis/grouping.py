from __future__ import annotations

from .models import CATEGORY_VALUES, Finding
from .severity import severity_rank


def _sort_key(finding: Finding) -> tuple[int, str, str]:
    return (-severity_rank(finding.severity), finding.fingerprint, finding.finding_id)


def group_by_category(findings: list[Finding]) -> dict[str, list[Finding]]:
    groups: dict[str, list[Finding]] = {category: [] for category in CATEGORY_VALUES}
    for finding in findings:
        if finding.category not in groups:
            raise ValueError(f"invalid category {finding.category!r}")
        groups[finding.category].append(finding)
    for category in CATEGORY_VALUES:
        groups[category].sort(key=_sort_key)
    return groups


def rank(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=_sort_key)
