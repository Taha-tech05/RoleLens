"""Icon-only and hidden-control filter (7.4), driven by DIGITAL SKILL.

It builds the agent-facing elements from the raw page. It never touches the real DOM.

low    : icon-only -> "[icon]" (aria-label/title/tooltip dropped); hover-only items removed;
         tooltips never shown; hover action is a no-op (see hover_action_allowed).
medium : icon-only -> "[icon]" until the agent has hovered that element; then its tooltip/label
         text appears. Hover-only items are visible only while actually revealed (after hover).
high   : normal accessible observation.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.observation import ObservedElement, RawElement, RawPage, RawTextBlock
from app.services.persona_agents.observation_builder import accessible_name
from app.services.persona_engine.config import PersonaEngineConfig


@dataclass
class ControlsDebug:
    removed_hover_only: list[str] = field(default_factory=list)
    masked_icons: list[str] = field(default_factory=list)
    revealed_tooltips: list[str] = field(default_factory=list)


def _tooltip_visible(level: str, cfg: PersonaEngineConfig, element_id: str, hovered: set[str]) -> bool:
    mode = cfg.tooltip_mode[level]
    return mode == "always" or (mode == "after_hover" and element_id in hovered)


def apply_control_filter(raw: RawPage, level: str, cfg: PersonaEngineConfig,
                         hovered_ids: set[str]) -> tuple[list[ObservedElement], ControlsDebug]:
    dbg = ControlsDebug()
    out: list[ObservedElement] = []
    for e in raw.elements:
        if e.hover_only and cfg.hover_menu_mode[level] == "remove":
            dbg.removed_hover_only.append(e.id)
            continue
        out.append(_build_element(e, level, cfg, hovered_ids, dbg))
    return out, dbg


def _build_element(e: RawElement, level: str, cfg: PersonaEngineConfig, hovered: set[str],
                   dbg: ControlsDebug) -> ObservedElement:
    props: dict = {}
    show_tip = _tooltip_visible(level, cfg, e.id, hovered)
    masked = False
    if e.icon_only and cfg.mask_icon_only[level]:
        if show_tip and (e.tooltip or e.aria_label):
            text = (e.tooltip or e.aria_label or "").strip()
            dbg.revealed_tooltips.append(e.id)
        else:
            text, masked = cfg.icon_placeholder, True
            dbg.masked_icons.append(e.id)
    else:
        text = accessible_name(e)
        if e.tooltip and show_tip and e.tooltip != text:
            props["tooltip"] = e.tooltip
            dbg.revealed_tooltips.append(e.id)
    if e.value:
        props["value"] = e.value
    return ObservedElement(id=e.id, role=e.role, visible_text=text, masked=masked, element_type=e.element_type,
                           enabled=e.enabled, interactable=e.enabled, options=e.options, properties=props)


def apply_control_filter_blocks(blocks: list[RawTextBlock], level: str, cfg: PersonaEngineConfig) -> list[RawTextBlock]:
    """Text-level part: tooltip popups and hover-menu text follow the same digital-skill rules."""
    out = []
    for b in blocks:
        if b.kind == "tooltip" and cfg.tooltip_mode[level] == "never":
            continue
        if b.hover_only and cfg.hover_menu_mode[level] == "remove":
            continue
        out.append(b)
    return out
