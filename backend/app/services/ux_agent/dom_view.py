"""Turn saved Dashboard A DOM into the simplified view the UX agent may see."""
from __future__ import annotations

import re
from pathlib import Path

import lxml.html

from .schemas import ElementView

_WS = re.compile(r"\s+")
_HIDDEN_STYLE = re.compile(r"(display\s*:\s*none|visibility\s*:\s*hidden)", re.I)
_SKIP_TAGS = ("script", "style", "noscript", "template")


def normalize_text(value: str | None) -> str:
    return _WS.sub(" ", value or "").strip()


def _prepare_document(html: str):
    doc = lxml.html.fromstring(html or "<html></html>")
    for node in doc.xpath("|".join(f"//{tag}" for tag in _SKIP_TAGS)):
        node.drop_tree()
    return doc


def visible_text_from_html(html: str, max_chars: int = 4000) -> str:
    doc = _prepare_document(html)
    body = doc.body if doc.body is not None else doc
    return normalize_text(body.text_content())[:max_chars]


def _is_hidden(element) -> bool:
    if element.get("hidden") is not None:
        return True
    if (element.get("aria-hidden") or "").lower() == "true":
        return True
    return bool(_HIDDEN_STYLE.search(element.get("style") or ""))


def _label_for(element) -> str:
    tag = element.tag
    if tag == "input":
        for attr in ("aria-label", "placeholder", "title", "value", "name"):
            value = element.get(attr)
            if value:
                return normalize_text(value)
        return normalize_text(element.get("type") or "input")
    if tag in {"a", "button"}:
        text = normalize_text(element.text_content())
        if text:
            return text
        return normalize_text(element.get("aria-label") or element.get("title") or "")
    return normalize_text(element.text_content())


def _role_for(element) -> str:
    tag = element.tag
    if tag == "input":
        return f"input:{normalize_text(element.get('type') or 'text') or 'text'}"
    return {
        "a": "link",
        "button": "button",
        "select": "select",
        "textarea": "textbox",
        "label": "label",
        "th": "columnheader",
        "h1": "heading",
        "h2": "heading",
        "h3": "heading",
    }.get(tag, tag)


def elements_from_html(html: str, max_elements: int = 80) -> list[ElementView]:
    doc = _prepare_document(html)
    xpath = "//a|//button|//input|//select|//textarea|//label|//th|//h1|//h2|//h3"
    elements: list[ElementView] = []
    seen: set[tuple[str, str]] = set()
    for node in doc.xpath(xpath):
        if len(elements) >= max_elements:
            break
        if _is_hidden(node):
            continue
        role = _role_for(node)
        label = _label_for(node)
        if not label:
            continue
        key = (role, label)
        if key in seen:
            continue
        seen.add(key)
        elements.append(ElementView(id=f"e{len(elements) + 1}", role=role, visible_text=label))
    return elements


def load_dom_view(path: str | Path, max_chars: int = 4000, max_elements: int = 80) -> tuple[str, list[ElementView]]:
    html = Path(path).read_text(encoding="utf-8", errors="replace")
    return visible_text_from_html(html, max_chars=max_chars), elements_from_html(html, max_elements=max_elements)
