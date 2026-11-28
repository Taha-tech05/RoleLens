"""Reading-budget filter (7.2): truncate each text BLOCK to N words by literacy level.

Headings, labels, status and error blocks are exempt (configurable) so navigation anchors and
outcome feedback are never cut. The filter only edits the agent's copy of the text; the real
page (and the outcome checker, which reads the real page/DB) are untouched.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.schemas.observation import RawTextBlock
from app.services.persona_engine.config import PersonaEngineConfig


@dataclass
class TruncationRecord:
    index: int
    kind: str
    original_words: int
    kept_words: int      # the removed text is NOT stored here, only counts (debug without leaking)


def truncate_words(text: str, limit: int | None, marker: str = "…") -> tuple[str, bool]:
    if limit is None:
        return text, False
    words = text.split()
    if len(words) <= limit:
        return text, False
    return " ".join(words[:limit]) + marker, True


def apply_reading_budget(blocks: list[RawTextBlock], level: str,
                         cfg: PersonaEngineConfig) -> tuple[list[RawTextBlock], list[TruncationRecord]]:
    limit = cfg.reading_budget_words[level]
    out: list[RawTextBlock] = []
    log: list[TruncationRecord] = []
    for i, b in enumerate(blocks):
        if b.kind in cfg.reading_exempt_kinds:
            out.append(b)
            continue
        new, cut = truncate_words(b.text, limit, cfg.truncation_marker)
        if cut:
            log.append(TruncationRecord(i, b.kind, len(b.text.split()), len(new.rstrip(cfg.truncation_marker).split())))
        out.append(b.model_copy(update={"text": new}))
    return out, log
