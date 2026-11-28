from __future__ import annotations

import hashlib
import json
import re

from .models import Finding

_WHITESPACE_RE = re.compile(r"\s+")
_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _normalize_part(value: object) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = _WHITESPACE_RE.sub(" ", text)
    text = _SLUG_RE.sub("-", text)
    return text.strip("-")


def make_fingerprint(
    role: object,
    task_id: object,
    page: object,
    element: object,
    issue_type: object,
) -> str:
    return "|".join(
        _normalize_part(part) for part in (role, task_id, page, element, issue_type)
    )


def issue_key(finding: object) -> str:
    """The issue type; without one, a digest of the evidence so that different problems stay separate.

    Findings with neither type nor matching evidence text are deliberately not merged, so producers should
    set ``issue_type`` to get reliable cross-run deduplication and run diffs.
    """
    issue_type = getattr(finding, "issue_type", "") or ""
    if issue_type:
        return str(issue_type)
    evidence = getattr(finding, "evidence", "") or ""
    if isinstance(evidence, str):
        try:
            evidence = json.loads(evidence)
        except ValueError:
            pass
    if isinstance(evidence, dict):
        evidence = evidence.get("description") or json.dumps(evidence, sort_keys=True, default=str)
    text = _WHITESPACE_RE.sub(" ", str(evidence)).strip().lower()
    if not text:  # nothing to compare: keep it separate instead of merging every such finding on the element
        return "unspecified-" + str(getattr(finding, "finding_id", "") or id(finding))
    return "unspecified-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def apply_fingerprints(findings: list[Finding]) -> list[Finding]:
    for finding in findings:
        if not finding.fingerprint:
            finding.fingerprint = make_fingerprint(
                finding.role,
                finding.task_id,
                finding.page,
                finding.element,
                issue_key(finding),
            )
    return findings
