"""Constrained observation (owner: Ali).

Shared fields (frozen contract): page_url, elements[{id, role, visible_text, masked}],
text_blocks, step, budget_left.  Extra element fields (element_type, enabled,
interactable, properties, options) are backward-compatible additions required by the
agent (A3 6.3); teammates may ignore them.

The RAW models (RawPage etc.) are internal to the Persona Engine. They never reach the agent.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ObservedElement(BaseModel):
    id: str
    role: str
    visible_text: str
    masked: bool = False
    element_type: str = ""          # e.g. button, link, textbox, select
    enabled: bool = True
    interactable: bool = True
    options: list[str] | None = None  # select options (already filtered)
    properties: dict[str, Any] = Field(default_factory=dict)  # only agent-safe properties


class ConstrainedObservation(BaseModel):
    page_url: str
    elements: list[ObservedElement]
    text_blocks: list[str]
    step: int
    budget_left: int


# ---------------- internal raw models (never shown to the agent) ----------------
class RawElement(BaseModel):
    id: str
    role: str
    element_type: str
    text: str = ""                  # visible text content
    aria_label: str | None = None
    title: str | None = None
    tooltip: str | None = None      # data-tooltip / title used as tooltip
    placeholder: str | None = None
    value: str | None = None
    enabled: bool = True
    icon_only: bool = False
    hover_only: bool = False        # revealed only by hovering a trigger (CSS :hover / data-hover-menu)
    options: list[str] | None = None
    href: str | None = None


class RawTextBlock(BaseModel):
    kind: str                        # heading | label | paragraph | status | error | tooltip
    text: str
    hover_only: bool = False


class RawPage(BaseModel):
    url: str
    title: str = ""
    elements: list[RawElement]
    text_blocks: list[RawTextBlock]
