"""Data models for before/after run diffs.

The diff reuses the frozen ``Finding`` contract from the synthesis package. It
only reads findings; it never mutates them. Serialization is deliberately
plain (dicts, lists, scalars) so the result can be written as JSON without any
third-party dependency.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

try:  # Imported as ``app.services.report_diff`` (normal application import).
    from ..synthesis.models import Finding
except ImportError:  # Imported as top-level ``report_diff`` (tests / scripts).
    from synthesis.models import Finding


_FINDING_FIELDS = (
    "finding_id",
    "run_id",
    "source",
    "category",
    "severity",
    "role",
    "task_id",
    "page",
    "element",
    "evidence",
    "fingerprint",
    "issue_type",
    "impact",
    "frequency",
    "role_blocking",
    "run_ids",
)

_FINDING_DEFAULTS: dict[str, Any] = {
    "finding_id": "",
    "run_id": "",
    "source": "",
    "category": "",
    "severity": "",
    "role": "",
    "task_id": "",
    "page": "",
    "element": "",
    "evidence": "",
    "fingerprint": "",
    "issue_type": "",
    "impact": None,
    "frequency": None,
    "role_blocking": False,
    "run_ids": (),
}


def _finding_to_dict(finding: Any) -> dict[str, Any]:
    """Serialize any finding-like object using the frozen ``Finding`` fields."""
    data: dict[str, Any] = {}
    for name in _FINDING_FIELDS:
        value = getattr(finding, name, _FINDING_DEFAULTS[name])
        if name == "run_ids":
            value = list(value or [])
        data[name] = value
    return data


def _finding_from_dict(data: dict[str, Any]) -> Finding:
    values = {
        name: data.get(name, _FINDING_DEFAULTS[name]) for name in _FINDING_FIELDS
    }
    values["run_ids"] = list(values.get("run_ids") or [])
    return Finding(**values)


@dataclass
class DiffEntry:
    """One fingerprint within a diff section.

    ``finding`` is the deterministic representative (lowest ``finding_id``) for
    the whole fingerprint. ``by_source`` holds one representative per source so
    agent and detector findings are never collapsed into a single source, and
    ``run_ids`` aggregates every contributing run.
    """

    fingerprint: str
    finding: Finding
    by_source: dict[str, Finding] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    run_ids: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "fingerprint": self.fingerprint,
            "finding": _finding_to_dict(self.finding),
            "by_source": {
                source: _finding_to_dict(finding)
                for source, finding in sorted(self.by_source.items())
            },
            "sources": list(self.sources),
            "run_ids": list(self.run_ids),
        }

    to_dict = as_dict

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DiffEntry":
        return cls(
            fingerprint=str(data.get("fingerprint", "")),
            finding=_finding_from_dict(data.get("finding", {})),
            by_source={
                source: _finding_from_dict(finding)
                for source, finding in (data.get("by_source") or {}).items()
            },
            sources=list(data.get("sources") or []),
            run_ids=list(data.get("run_ids") or []),
        )


@dataclass
class RunDiff:
    """Before/after diff split into resolved, still-present, and new findings."""

    resolved: list[DiffEntry] = field(default_factory=list)
    still_present: list[DiffEntry] = field(default_factory=list)
    new: list[DiffEntry] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "resolved": [entry.as_dict() for entry in self.resolved],
            "still_present": [entry.as_dict() for entry in self.still_present],
            "new": [entry.as_dict() for entry in self.new],
            "counts": dict(self.counts),
        }

    to_dict = as_dict

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunDiff":
        return cls(
            resolved=[
                DiffEntry.from_dict(entry) for entry in (data.get("resolved") or [])
            ],
            still_present=[
                DiffEntry.from_dict(entry)
                for entry in (data.get("still_present") or [])
            ],
            new=[DiffEntry.from_dict(entry) for entry in (data.get("new") or [])],
            counts=dict(data.get("counts") or {}),
        )
