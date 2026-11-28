"""Patience-budget tracker (7.6), a separate service.

Counts steps, back-tracks and repeated failed actions. When the persona's budget is hit the
engine FORCES give_up("too confusing"); the agent loop executes it without asking the model, so
the agent cannot ignore it. Patience can only stop a run EARLIER than the global 35-step budget.

Definitions (documented in docs/persona_engine.md):
  * step       : one executed action (including report_issue/hover).
  * backtrack  : a `back` action, OR navigating to a page URL already visited earlier in the run,
                 OR the Nth identical failed action in a row once N >= repeat_fail_threshold.
  * exhausted  : steps >= patience_steps[level]  OR  backtracks >= patience_backtracks[level]
                 (budget fully spent; the forced give_up happens at the start of the next step).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.services.persona_engine.config import PersonaEngineConfig


@dataclass
class PatienceState:
    steps: int = 0
    backtracks: int = 0
    repeated_failures: int = 0
    visited_urls: list[str] = field(default_factory=list)
    last_failed: tuple[str, str | None] | None = None
    fail_streak: int = 0


class PatienceTracker:
    def __init__(self, level: str, cfg: PersonaEngineConfig):
        self.level, self.cfg = level, cfg
        self.state = PatienceState()
        self.max_steps = min(cfg.patience_steps[level], cfg.global_step_budget)  # never beyond global budget
        self.max_backtracks = cfg.patience_backtracks[level]

    def observe_url(self, url: str) -> None:
        if not self.state.visited_urls or self.state.visited_urls[-1] != url:
            if url in self.state.visited_urls[:-1]:       # returned to an earlier page => back-track
                self.state.backtracks += 1
            self.state.visited_urls.append(url)

    def record_action(self, action: str, target_id: str | None, ok: bool) -> bool:
        """Record an executed action. Returns True if it counted as a backtrack (explicit)."""
        s = self.state
        s.steps += 1
        counted = False
        if action == "back":
            s.backtracks += 1
            counted = True
        if not ok:
            key = (action, target_id)
            s.fail_streak = s.fail_streak + 1 if s.last_failed == key else 1
            s.last_failed = key
            if s.fail_streak >= self.cfg.repeat_fail_threshold:
                s.repeated_failures += 1
                s.backtracks += 1
                counted = True
        else:
            s.last_failed, s.fail_streak = None, 0
        return counted

    @property
    def exhausted(self) -> bool:
        return self.state.steps >= self.max_steps or self.state.backtracks >= self.max_backtracks

    def steps_left(self) -> int:
        return max(0, self.max_steps - self.state.steps)

    def summary(self) -> dict:
        s = self.state
        return {"steps": s.steps, "backtracks": s.backtracks, "repeated_failures": s.repeated_failures,
                "max_steps": self.max_steps, "max_backtracks": self.max_backtracks, "exhausted": self.exhausted}
