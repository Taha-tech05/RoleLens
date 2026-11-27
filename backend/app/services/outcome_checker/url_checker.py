"""Type 1: URL match (A5 8.1). Success depends only on the FINAL URL, not on the path taken.

expected value forms:
  "https://host/path"                      -> match "exact" (full URL, trailing slash and fragment ignored)
  "/consent"                               -> match "path"  (path only; origin taken from the actual URL)
  {"url": ..., "match": MODE}  MODE in:
      exact        scheme+host+path+query must be equal
      ignore_query scheme+host+path equal
      path         path equal (any origin, query ignored)
      prefix       actual path startswith expected path
      regex        regex search on the full actual URL
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from app.schemas.outcome import OutcomeResult

MODES = {"exact", "ignore_query", "path", "prefix", "regex"}


def _norm_path(p: str) -> str:
    return p.rstrip("/") or "/"


def check_url(actual_url: str, expected) -> OutcomeResult:
    spec = expected if isinstance(expected, dict) else {"url": expected}
    exp = spec["url"]
    mode = spec.get("match") or ("path" if str(exp).startswith("/") else "exact")
    if mode not in MODES:
        raise ValueError(f"unknown url match mode {mode!r}")
    a, e = urlparse(actual_url), urlparse(exp)
    if mode == "exact":
        ok = (a.scheme, a.netloc, _norm_path(a.path), a.query) == (e.scheme, e.netloc, _norm_path(e.path), e.query)
    elif mode == "ignore_query":
        ok = (a.scheme, a.netloc, _norm_path(a.path)) == (e.scheme, e.netloc, _norm_path(e.path))
    elif mode == "path":
        ok = _norm_path(a.path) == _norm_path(e.path)
    elif mode == "prefix":
        ok = _norm_path(a.path).startswith(_norm_path(e.path))
    else:
        ok = re.search(exp, actual_url) is not None
    return OutcomeResult(success=ok, outcome_type="url", verification_method=f"url_{mode}",
                         evidence={"final_url": actual_url, "expected_url": exp, "match_mode": mode},
                         actual_value=actual_url, expected_value=exp, judge_based=False,
                         reason="final URL matches" if ok else "final URL does not match the expected URL")
