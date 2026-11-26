"""Type 2: expected text present on the final page (reads the REAL page, never the constrained observation)."""
from __future__ import annotations

import re

from app.schemas.outcome import OutcomeResult


def check_text(page_text: str, page_url: str, expected) -> OutcomeResult:
    spec = expected if isinstance(expected, dict) else {"text": expected}
    needle = spec["text"]
    flags = 0 if spec.get("case_sensitive") else re.I
    pattern = needle if spec.get("regex") else re.escape(needle)
    m = re.search(pattern, page_text, flags)
    snippet = None
    if m:
        s, e = max(0, m.start() - 40), min(len(page_text), m.end() + 40)
        snippet = page_text[s:e].replace("\n", " ")
    return OutcomeResult(success=m is not None, outcome_type="text", verification_method="text_regex" if spec.get("regex") else "text_contains",
                         evidence={"page_url": page_url, "matched_text": m.group(0) if m else None, "snippet": snippet},
                         actual_value=m.group(0) if m else None, expected_value=needle, judge_based=False,
                         reason="expected text is present" if m else "expected text not found on the final page")
