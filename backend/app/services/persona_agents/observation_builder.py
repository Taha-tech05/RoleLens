"""Raw page extraction + element-id resolution.

``extract_raw_page`` reads the live page (read-only). Its output is INTERNAL: only
observation providers (full view for C1/C2, Persona Engine for C3) may call it, and they
return a ConstrainedObservation. The agent never sees a RawPage.
"""
from __future__ import annotations

from pathlib import Path

from app.schemas.observation import (ConstrainedObservation, ObservedElement, RawElement, RawPage,
                                     RawTextBlock)

_JS = (Path(__file__).with_name("extract.js")).read_text(encoding="utf-8")


def extract_raw_page(page) -> RawPage:
    data = page.evaluate(_JS)
    return RawPage(url=data["url"], title=data["title"],
                   elements=[RawElement(**e) for e in data["elements"]],
                   text_blocks=[RawTextBlock(**b) for b in data["text_blocks"]])


def accessible_name(e: RawElement) -> str:
    """Full-access (normal accessibility tree) name of an element."""
    return (e.text or e.aria_label or e.title or e.placeholder or e.value or "").strip()


def full_observation(raw: RawPage, step: int, budget_left: int) -> ConstrainedObservation:
    """Normal, unrestricted observation (C1/C2 and 'high' level): every visible element and text block."""
    els = []
    for e in raw.elements:
        props = {}
        if e.tooltip:
            props["tooltip"] = e.tooltip
        if e.value:
            props["value"] = e.value
        els.append(ObservedElement(id=e.id, role=e.role, visible_text=accessible_name(e), masked=False,
                                   element_type=e.element_type, enabled=e.enabled, interactable=e.enabled,
                                   options=e.options, properties=props))
    return ConstrainedObservation(page_url=raw.url, elements=els, text_blocks=[b.text for b in raw.text_blocks],
                                  step=step, budget_left=budget_left)


def resolve_element(page, element_id: str):
    """Return a Playwright ElementHandle for an id issued in the latest extraction, or None."""
    h = page.evaluate_handle("id => (window.__rl && window.__rl.rev.get(id)) || null", element_id)
    return h.as_element()
