"""Pure functions for diffing two runs' findings.

Findings are grouped by fingerprint. A fingerprint only in ``before`` is
``resolved``, only in ``after`` is ``new``, and in both is ``still_present``.
Grouping keeps one representative per source so agent and detector findings
remain distinct; their tags are never merged.
"""

from __future__ import annotations

from typing import Any, Iterable

from .models import DiffEntry, RunDiff

try:  # Imported as ``app.services.report_diff`` (normal application import).
    from ..synthesis.fingerprint import issue_key, make_fingerprint
except ImportError:  # Imported as top-level ``report_diff`` (tests / scripts).
    from synthesis.fingerprint import issue_key, make_fingerprint


def _attr(finding: Any, name: str, default: Any = "") -> Any:
    return getattr(finding, name, default)


def _fingerprint_of(finding: Any) -> str:
    fingerprint = _attr(finding, "fingerprint", "") or ""
    fingerprint = str(fingerprint).strip()
    if fingerprint:
        return fingerprint
    return make_fingerprint(
        _attr(finding, "role"),
        _attr(finding, "task_id"),
        _attr(finding, "page"),
        _attr(finding, "element"),
        issue_key(finding),
    )


def _sort_key(finding: Any) -> tuple[str, str]:
    return (
        str(_attr(finding, "finding_id", "")),
        str(_attr(finding, "source", "")),
    )


def _group_by_fingerprint(findings: Iterable[Any]) -> dict[str, list[Any]]:
    groups: dict[str, list[Any]] = {}
    for finding in findings:
        groups.setdefault(_fingerprint_of(finding), []).append(finding)
    return groups


def _collect_run_ids(members: Iterable[Any]) -> list[str]:
    run_ids: set[str] = set()
    for member in members:
        run_id = _attr(member, "run_id", None)
        if run_id:
            run_ids.add(str(run_id))
        for extra in _attr(member, "run_ids", None) or []:
            if extra:
                run_ids.add(str(extra))
    return sorted(run_ids)


def _build_entry(fingerprint: str, members: list[Any]) -> DiffEntry:
    ordered = sorted(members, key=_sort_key)
    by_source: dict[str, Any] = {}
    for finding in ordered:
        source = str(_attr(finding, "source", ""))
        if source not in by_source:
            by_source[source] = finding
    sources = sorted(by_source)
    return DiffEntry(
        fingerprint=fingerprint,
        finding=ordered[0],
        by_source={source: by_source[source] for source in sources},
        sources=sources,
        run_ids=_collect_run_ids(members),
    )


def diff_runs(before: list[Any], after: list[Any]) -> RunDiff:
    """Classify fingerprints across two runs.

    Accepts ``Finding`` instances or any objects exposing the same attributes.
    Inputs are never mutated.
    """
    before_groups = _group_by_fingerprint(list(before or []))
    after_groups = _group_by_fingerprint(list(after or []))

    before_fingerprints = set(before_groups)
    after_fingerprints = set(after_groups)

    resolved = [
        _build_entry(fingerprint, before_groups[fingerprint])
        for fingerprint in sorted(before_fingerprints - after_fingerprints)
    ]
    new = [
        _build_entry(fingerprint, after_groups[fingerprint])
        for fingerprint in sorted(after_fingerprints - before_fingerprints)
    ]
    still_present = [
        _build_entry(
            fingerprint,
            before_groups[fingerprint] + after_groups[fingerprint],
        )
        for fingerprint in sorted(before_fingerprints & after_fingerprints)
    ]

    counts = {
        "resolved": len(resolved),
        "still_present": len(still_present),
        "new": len(new),
        "total": len(resolved) + len(still_present) + len(new),
    }

    return RunDiff(
        resolved=resolved,
        still_present=still_present,
        new=new,
        counts=counts,
    )
