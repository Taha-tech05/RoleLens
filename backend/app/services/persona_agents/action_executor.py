"""Executes VALIDATED actions through Playwright. The LLM never supplies selectors or code.

Targets are resolved only from ids issued in the latest observation; an id that was filtered out of the
(constrained) observation is rejected before any browser call, so the agent cannot reach hidden controls.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.actions import Back, Click, Finish, GiveUp, Hover, ReportIssue, Select, Type
from app.schemas.observation import ConstrainedObservation
from app.services.persona_agents.observation_builder import resolve_element
from app.services.persona_engine.engine import ObservationProvider

CLICK_TIMEOUT_MS = 4000


@dataclass
class ExecResult:
    ok: bool
    message: str = "ok"                  # agent-safe, deliberately generic
    url_after: str | None = None
    effects: list[str] = field(default_factory=list)


def validate_target(action, obs: ConstrainedObservation) -> str | None:
    """Return an error string if the action references an id the agent was not shown."""
    if getattr(action, "id", None) is None:
        return None
    ids = {e.id for e in obs.elements}
    if action.id not in ids:
        return f"id {action.id!r} is not in the current observation"
    return None


def outline(handle) -> None:
    try:
        handle.evaluate("e => { e.__rlPrev = e.style.outline; e.style.outline = '3px solid #e11d48'; "
                        "e.style.outlineOffset = '2px'; }")
    except Exception:
        pass


def remove_outline(handle) -> None:
    try:
        handle.evaluate("e => { e.style.outline = e.__rlPrev || ''; e.style.outlineOffset = ''; }")
    except Exception:
        pass


def execute(page, action, obs: ConstrainedObservation, provider: ObservationProvider, handle=None) -> ExecResult:
    if isinstance(action, (Finish, GiveUp, ReportIssue)):
        return ExecResult(True, url_after=page.url)
    if isinstance(action, Back):
        resp = page.go_back(wait_until="domcontentloaded")
        ok = resp is not None or page.url != "about:blank"
        return ExecResult(ok, "ok" if ok else "cannot go back", page.url, [] if ok else ["failed"])
    if isinstance(action, Hover) and not provider.hover_allowed():
        return ExecResult(False, "hover has no effect here", page.url, ["failed"])  # nothing is executed
    if handle is None:
        handle = resolve_element(page, action.id)
    if handle is None:
        return ExecResult(False, "that element is no longer available", page.url, ["failed"])
    try:
        if isinstance(action, Click):
            handle.click(timeout=CLICK_TIMEOUT_MS)
            _settle(page)
        elif isinstance(action, Type):
            handle.fill(action.text, timeout=CLICK_TIMEOUT_MS)
        elif isinstance(action, Select):
            el = next(e for e in obs.elements if e.id == action.id)
            opts = el.options or []
            want = action.value.strip().lower()
            idx = next((i for i, o in enumerate(opts) if o.strip().lower() == want), None)
            if idx is None:
                return ExecResult(False, "that option does not exist", page.url, ["failed"])
            handle.select_option(index=idx, timeout=CLICK_TIMEOUT_MS)
        elif isinstance(action, Hover):
            handle.hover(timeout=CLICK_TIMEOUT_MS)
            page.wait_for_timeout(250)
        return ExecResult(True, url_after=page.url)
    except Exception as exc:                       # Playwright timeouts, detached element, not editable ...
        return ExecResult(False, "the action could not be performed", page.url, ["failed"])


def _settle(page) -> None:
    try:
        page.wait_for_load_state("domcontentloaded", timeout=3000)
    except Exception:
        pass
    page.wait_for_timeout(150)
