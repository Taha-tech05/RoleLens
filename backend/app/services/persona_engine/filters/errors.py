"""Error-message filter (7.5).

low    : technical codes/stack text -> "[error text]"; plain-language sentences preserved.
medium : plain-language part only (technical codes and stack text removed).
high   : full message.
"""
from __future__ import annotations

import re

from app.services.persona_engine.config import PersonaEngineConfig

# Technical spans: error codes, exception names, hex, status codes, SQLSTATE, UUIDs, file paths, bracketed codes.
_TECH = re.compile(
    r"(?:\bat\s+[\w.$<>]+\([^)]*\))"                      # inline stack frame: at com.x.Y(Y.java:12)
    r"|(?:\b[a-z_]\w*(?:\.\w+){2,}(?:\([^)]*\))?)"        # dotted qualified names: app.service.save
    r"|(?:\b(?:HTTP|ERR|ERROR|E)[ _\-:]?\d{3,5}\b)"
    r"|(?:\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b)"
    r"|(?:\b\w+(?:Exception|Error)\b)"
    r"|(?:\b0x[0-9a-fA-F]+\b)"
    r"|(?:\bSQLSTATE\W*\w*)"
    r"|(?:\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b)"
    r"|(?:(?:/|[A-Za-z]:\\)[\w./\\-]+\.\w+(?::\d+)*)"
    r"|(?:\b(?:status|code|errno)\s*[:=#]?\s*\d{3,5}\b)"
    r"|(?:\[[A-Z0-9_:\-]{4,}\])"
    r"|(?:\b[A-Z]{2,}-?\d{3,}\b)"
)
_STACK_LINE = re.compile(r"^\s*(?:at\s+\S+|File\s+\".+\"|Traceback.*|\s*\^+)\s*.*$")


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p for p in parts if p.strip()]


def filter_error_text(text: str, level: str, cfg: PersonaEngineConfig) -> str:
    mode = cfg.error_mode[level]
    if mode == "full":
        return text
    token = cfg.error_text_token
    kept: list[str] = []
    for sent in _sentences(text):
        if _STACK_LINE.match(sent):
            continue                                   # implementation detail: hidden for low and medium
        replaced = _TECH.sub("\0", sent)
        if mode == "mask_codes":
            replaced = re.sub(r"\0(?:[\s,:;/\-]*\0)*", token, replaced)
        else:  # plain_only
            replaced = replaced.replace("\0", "")
        for _ in range(2):  # two passes: removing "()" can expose a dangling ":" before the full stop
            replaced = re.sub(r"\(\s*\)|\[\s*\]|\s*:\s*(?=$|[.!?])", "", replaced)
        replaced = re.sub(r"\s{2,}", " ", replaced).strip(" -:;,")
        if mode == "plain_only" and not re.search(r"[A-Za-z]{2,}", replaced):
            continue                                   # nothing plain-language left
        if replaced:
            kept.append(replaced)
    result = " ".join(kept).strip()
    if not result:
        return token if mode == "mask_codes" else ""
    return result
