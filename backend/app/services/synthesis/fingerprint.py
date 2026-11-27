from __future__ import annotations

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


def apply_fingerprints(findings: list[Finding]) -> list[Finding]:
    for finding in findings:
        if not finding.fingerprint:
            finding.fingerprint = make_fingerprint(
                finding.role,
                finding.task_id,
                finding.page,
                finding.element,
                finding.issue_type,
            )
    return findings
