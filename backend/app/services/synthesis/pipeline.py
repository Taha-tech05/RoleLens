from __future__ import annotations

import copy

from .dedup import dedup
from .fingerprint import apply_fingerprints
from .grouping import group_by_category, rank
from .models import (
    CATEGORY_VALUES,
    SEVERITY_VALUES,
    SOURCE_VALUES,
    Finding,
    SynthesisResult,
    validate_finding,
)
from .severity import apply_severity, derive_severity


def synthesize(findings: list[Finding]) -> SynthesisResult:
    items = copy.deepcopy(list(findings))

    for finding in items:
        validate_finding(finding)

    apply_fingerprints(items)
    for finding in items:
        apply_severity(finding)
        finding.severity_derived = not finding.severity
        if finding.severity_derived:  # provisional value, used to pick each duplicate group's representative
            finding.severity = derive_severity(finding, 1)

    merged = dedup(items)
    for finding in merged:  # the number of runs is only known after cross-run dedup
        if finding.severity_derived:
            finding.severity = derive_severity(finding, len(finding.run_ids))
    groups = group_by_category(merged)
    ranked = rank(merged)

    by_category = {category: 0 for category in CATEGORY_VALUES}
    by_severity = {severity: 0 for severity in SEVERITY_VALUES}
    by_source = {source: 0 for source in SOURCE_VALUES}

    for finding in merged:
        by_category[finding.category] += 1
        by_severity[finding.severity] = by_severity.get(finding.severity, 0) + 1
        by_source[finding.source] += 1

    agent_found_count = by_source.get("agent", 0)
    detector_found_count = by_source.get("axe", 0) + by_source.get("detector", 0)

    counts = {
        "total": len(merged),
        "by_category": by_category,
        "by_severity": by_severity,
        "by_source": by_source,
    }

    return SynthesisResult(
        findings=ranked,
        groups=groups,
        counts=counts,
        source_breakdown=dict(by_source),
        agent_found_count=agent_found_count,
        detector_found_count=detector_found_count,
    )
