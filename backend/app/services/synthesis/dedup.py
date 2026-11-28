from __future__ import annotations

from dataclasses import replace

from .models import Finding
from .severity import severity_rank


def _sort_key(finding: Finding) -> tuple[str, str, str, str]:
    return (finding.fingerprint, finding.source, finding.run_id, finding.finding_id)


def _representative_key(finding: Finding) -> tuple[int, int]:
    impact = finding.impact if finding.impact is not None else 0
    return (severity_rank(finding.severity), impact)


def dedup(findings: list[Finding]) -> list[Finding]:
    ordered = sorted(findings, key=_sort_key)
    buckets: dict[tuple[str, str], list[Finding]] = {}
    for finding in ordered:
        buckets.setdefault((finding.fingerprint, finding.source), []).append(finding)

    merged: list[Finding] = []
    for bucket_key in sorted(buckets):
        members = buckets[bucket_key]
        representative = members[0]
        representative_key = _representative_key(representative)
        for candidate in members[1:]:
            candidate_key = _representative_key(candidate)
            if candidate_key > representative_key:
                representative = candidate
                representative_key = candidate_key
        run_ids = sorted(
            {
                run_id
                for member in members
                for run_id in ([member.run_id] + list(member.run_ids))
                if run_id
            }
        )
        merged.append(replace(representative, run_ids=run_ids))

    merged.sort(key=_sort_key)
    return merged
