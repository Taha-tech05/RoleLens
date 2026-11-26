"""Vocabulary filter (7.3).

A word is UNFAMILIAR to a persona if
  * it is not among the top-N most common English words (public word-frequency list), OR
  * it appears in the domain-jargon list (supplied unmarked by the teammates) and the persona
    has no lay familiarity with it.
Unfamiliar words are replaced by ``[unfamiliar word]``. Numbers, short words and bracketed
placeholders such as ``[icon]`` are never touched.

The filter has NO knowledge of planted issues: its only inputs are a frequency list, a jargon
list and thresholds.
"""
from __future__ import annotations

import re
from functools import lru_cache

from app.services.persona_engine.config import PersonaEngineConfig, read_lines

_TOKEN = re.compile(r"\[[^\]]*\]|[A-Za-z][A-Za-z'’\-]*")


@lru_cache(maxsize=8)
def _top_words(n: int, source: str, wordlist_file: str | None) -> frozenset[str]:
    if wordlist_file:
        return frozenset(read_lines(wordlist_file))  # one word per line, most common first
    if source == "wordfreq":
        from wordfreq import top_n_list
        return frozenset(top_n_list("en", n))
    raise ValueError(f"unknown vocab_source {source!r}")


class Vocabulary:
    """Familiar-word test for one persona level."""

    def __init__(self, level: str, cfg: PersonaEngineConfig):
        self.level = level
        self.cfg = cfg
        n = cfg.vocab_top_n[level]
        self.unrestricted = n is None
        self.common = frozenset() if n is None else _top_words(n, cfg.vocab_source, cfg.vocab_wordlist_file)
        self.jargon = read_lines(cfg.domain_jargon_file) if cfg.mask_jargon[level] else set()
        self.lay = read_lines(cfg.lay_terms_file) if cfg.lay_terms_exempt[level] else set()

    def is_familiar(self, word: str) -> bool:
        w = word.lower().strip("'’-")
        if len(w) < self.cfg.min_word_len:
            return True
        if w in self.jargon and w not in self.lay:
            return False
        if self.unrestricted:
            return True
        if w in self.lay:
            return True
        # naive plural/verb stemming so "appointments" matches "appointment"
        stems = {w, w.rstrip("s"), w[:-2] if w.endswith("es") else w, w[:-3] if w.endswith("ing") else w,
                 w[:-2] if w.endswith("ed") else w}
        return any(s in self.common for s in stems)


def apply_vocabulary(text: str, vocab: Vocabulary) -> tuple[str, int]:
    """Return (filtered text, number of words replaced)."""
    if vocab.unrestricted and not vocab.jargon:
        return text, 0
    count = 0
    token = vocab.cfg.unfamiliar_token

    def repl(m: re.Match) -> str:
        nonlocal count
        s = m.group(0)
        if s.startswith("["):
            return s
        if vocab.is_familiar(s):
            return s
        count += 1
        return token

    return _TOKEN.sub(repl, text), count
