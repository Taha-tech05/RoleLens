"""Persona Engine central configuration (A4 7.7).

EVERY tunable parameter lives here. Values are *experimental starting values*, not facts about
real people (see docs/persona_engine.md). After the week-3 freeze they are immutable: see freeze.py.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import BACKEND_DIR

Level = Literal["low", "medium", "high"]
LEVELS: tuple[str, ...] = ("low", "medium", "high")
DATA_DIR = BACKEND_DIR / "data"

TOOLTIP_SCALE = ["never", "after_hover", "always"]
HOVER_MENU_SCALE = ["remove", "after_hover", "normal"]
ERROR_SCALE = ["mask_codes", "plain_only", "full"]


def _per_level(low, medium, high) -> dict[str, object]:
    return {"low": low, "medium": medium, "high": high}


class PersonaEngineConfig(BaseModel):
    version: str = "primary-v1"
    description: str = "Starting values from Proposal v2 Section 5 (not claims about real people)."

    # --- pipeline -------------------------------------------------------------------
    # Default order deviates from the brief's list by putting `controls` BEFORE `vocabulary`:
    # controls decides which strings (labels, revealed tooltips) the agent may see, so the
    # vocabulary filter must run on those final strings. Documented in docs/persona_engine.md.
    pipeline_order: list[str] = Field(default_factory=lambda: ["reading", "controls", "vocabulary", "errors", "patience"])

    # --- reading budget: words per text block (None = full text) --------------------
    reading_budget_words: dict[str, int | None] = Field(default_factory=lambda: _per_level(15, 40, None))
    reading_exempt_kinds: list[str] = Field(default_factory=lambda: ["heading", "label", "status", "error"])
    truncation_marker: str = "…"

    # --- vocabulary ------------------------------------------------------------------
    vocab_top_n: dict[str, int | None] = Field(default_factory=lambda: _per_level(5000, 20000, None))
    vocab_source: str = "wordfreq"                       # public English frequency list (wordfreq package)
    vocab_wordlist_file: str | None = None               # optional plain text file overriding the source
    domain_jargon_file: str = str(DATA_DIR / "domain_jargon_dev.txt")  # replaced by Taha/Hasan's unmarked list
    lay_terms_file: str = str(DATA_DIR / "lay_terms_dev.txt")
    mask_jargon: dict[str, bool] = Field(default_factory=lambda: _per_level(True, True, False))
    lay_terms_exempt: dict[str, bool] = Field(default_factory=lambda: _per_level(False, True, True))
    min_word_len: int = 3                                  # shorter tokens are never masked
    unfamiliar_token: str = "[unfamiliar word]"

    # --- icon-only / hidden controls (digital skill) ---------------------------------
    icon_placeholder: str = "[icon]"
    mask_icon_only: dict[str, bool] = Field(default_factory=lambda: _per_level(True, True, False))
    tooltip_mode: dict[str, str] = Field(default_factory=lambda: _per_level("never", "after_hover", "always"))
    hover_menu_mode: dict[str, str] = Field(default_factory=lambda: _per_level("remove", "after_hover", "normal"))
    hover_action_allowed: dict[str, bool] = Field(default_factory=lambda: _per_level(False, True, True))

    # --- error messages -----------------------------------------------------------------
    error_mode: dict[str, str] = Field(default_factory=lambda: _per_level("mask_codes", "plain_only", "full"))
    error_text_token: str = "[error text]"

    # --- patience ----------------------------------------------------------------------
    patience_steps: dict[str, int] = Field(default_factory=lambda: _per_level(15, 25, 35))
    patience_backtracks: dict[str, int] = Field(default_factory=lambda: _per_level(2, 4, 6))
    repeat_fail_threshold: int = 2          # identical failed action repeated this many times -> counts as a backtrack
    global_step_budget: int = 35            # patience can only stop EARLIER than this
    forced_give_up_reason: str = "too confusing"

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(), sort_keys=True, separators=(",", ":"))

    def sha256(self) -> str:
        return hashlib.sha256(self.canonical_json().encode()).hexdigest()


def default_config() -> PersonaEngineConfig:
    return PersonaEngineConfig()


def read_lines(path: str | None) -> set[str]:
    if not path or not Path(path).exists():
        return set()
    return {ln.strip().lower() for ln in Path(path).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}


# ---------------------------------------------------------------------------------------------
# Sensitivity configuration: one step LOWER (more restrictive) and one step HIGHER (less
# restrictive) for each parameter. It is a separate object; it never mutates the frozen primary.
# ---------------------------------------------------------------------------------------------
def _scale_num(v: int | None, factor: float, minimum: int = 1) -> int | None:
    return None if v is None else max(minimum, round(v * factor))


def _shift(value: str, scale: list[str], delta: int) -> str:
    i = scale.index(value)
    return scale[min(len(scale) - 1, max(0, i + delta))]


def sensitivity_config(base: PersonaEngineConfig, direction: Literal["lower", "higher"]) -> PersonaEngineConfig:
    d = -1 if direction == "lower" else 1
    f = 0.67 if direction == "lower" else 1.33
    c = base.model_copy(deep=True)
    c.version = f"{base.version}+sens-{direction}"
    c.description = f"Sensitivity variant ({direction}) of {base.version}; NOT the primary configuration."
    c.reading_budget_words = {k: _scale_num(v, f) for k, v in base.reading_budget_words.items()}
    c.vocab_top_n = {k: _scale_num(v, f, 100) for k, v in base.vocab_top_n.items()}
    c.tooltip_mode = {k: _shift(v, TOOLTIP_SCALE, d) for k, v in base.tooltip_mode.items()}
    c.hover_menu_mode = {k: _shift(v, HOVER_MENU_SCALE, d) for k, v in base.hover_menu_mode.items()}
    c.error_mode = {k: _shift(v, ERROR_SCALE, d) for k, v in base.error_mode.items()}
    c.patience_steps = {k: min(base.global_step_budget, _scale_num(v, f)) for k, v in base.patience_steps.items()}
    c.patience_backtracks = {k: _scale_num(v, f) for k, v in base.patience_backtracks.items()}
    c.repeat_fail_threshold = max(1, base.repeat_fail_threshold + d)
    return c
