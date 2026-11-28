"""Safety helpers: page text is DATA, never instructions; only whitelisted hosts are visited."""
from __future__ import annotations

import re
from urllib.parse import urlparse

_INJECTION_HINTS = re.compile(r"(ignore (all|previous) instructions|system prompt|you are now)", re.I)


def is_allowed_url(url: str, allowed_hosts: set[str]) -> bool:
    """Only authorised test dashboards may be visited by agents (about:blank allowed)."""
    if url.startswith("about:") or url.startswith("data:"):
        return True
    host = urlparse(url).hostname or ""
    return host in allowed_hosts


def flag_possible_injection(text: str) -> bool:
    """Heuristic flag only; page text is ALWAYS wrapped as untrusted data in prompts."""
    return bool(_INJECTION_HINTS.search(text))


def wrap_untrusted(text: str) -> str:
    # Escape a closing tag inside the page text so it cannot end the untrusted block early.
    text = text.replace("</untrusted_page_data", "<\\/untrusted_page_data")
    return f"<untrusted_page_data>\n{text}\n</untrusted_page_data>"
