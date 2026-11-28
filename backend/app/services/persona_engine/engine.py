"""Persona Engine pipeline (7.8) and the observation providers used by the agent.

Raw browser page -> extract -> [reading | controls | vocabulary | errors | patience] -> constrained
observation. The agent only ever receives what ``observe`` returns.

  FullObservationProvider : C1 / C2 -- normal, unmodified observation (no persona constraints).
  PersonaEngine           : C3      -- constrained observation + forced give_up when patience is spent.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from app.schemas.actions import GiveUp
from app.schemas.observation import ConstrainedObservation, ObservedElement, RawPage
from app.services.persona_agents.observation_builder import extract_raw_page, full_observation
from app.services.persona_engine.config import PersonaEngineConfig
from app.services.persona_engine.filters.controls import apply_control_filter, apply_control_filter_blocks
from app.services.persona_engine.filters.errors import filter_error_text
from app.services.persona_engine.filters.patience import PatienceTracker
from app.services.persona_engine.filters.reading_budget import apply_reading_budget
from app.services.persona_engine.filters.vocabulary import Vocabulary, apply_vocabulary

STAGES = {"reading", "controls", "vocabulary", "errors", "patience"}


@dataclass
class EngineOutput:
    observation: ConstrainedObservation
    forced_action: GiveUp | None = None
    debug: dict = field(default_factory=dict)   # stored in the trace for researchers; NEVER sent to the agent


class ObservationProvider(ABC):
    name: str

    @abstractmethod
    def observe(self, page, step: int, global_budget: int) -> EngineOutput: ...

    def record_action(self, action: str, target_id: str | None, ok: bool) -> bool:
        return False  # returns True if the action counted as a backtrack

    def hover_allowed(self) -> bool:
        return True

    def counters(self) -> dict:
        return {}


class FullObservationProvider(ObservationProvider):
    """C1/C2: the agent receives the normal observation."""
    name = "full"

    def __init__(self):
        self._backtracks = 0
        self._visited: list[str] = []

    def observe(self, page, step: int, global_budget: int) -> EngineOutput:
        raw = extract_raw_page(page)
        if not self._visited or self._visited[-1] != raw.url:
            if raw.url in self._visited[:-1]:
                self._backtracks += 1
            self._visited.append(raw.url)
        return EngineOutput(full_observation(raw, step, max(0, global_budget - (step - 1))), None, {"provider": "full"})

    def record_action(self, action, target_id, ok) -> bool:
        if action == "back":
            self._backtracks += 1
            return True
        return False

    def counters(self) -> dict:
        return {"backtracks": self._backtracks}


class PersonaEngine(ObservationProvider):
    name = "persona_engine"

    def __init__(self, cfg: PersonaEngineConfig, literacy: str, digital_skill: str):
        order = cfg.pipeline_order
        if not set(order) <= STAGES:
            raise ValueError(f"unknown pipeline stage in {order}")
        if "controls" in order and "vocabulary" in order and order.index("controls") > order.index("vocabulary"):
            raise ValueError("controls must run before vocabulary (it decides which strings the agent may see)")
        self.cfg, self.literacy, self.skill = cfg, literacy, digital_skill
        self.vocab = Vocabulary(literacy, cfg)
        self.patience = PatienceTracker(literacy, cfg)  # patience follows literacy level (proposal Section 5)
        self.hovered: set[str] = set()

    # -- pure pipeline on an already-extracted page (unit-testable without a browser) --
    def process(self, raw: RawPage, step: int, global_budget: int) -> EngineOutput:
        cfg = self.cfg
        blocks = list(raw.text_blocks)
        elements: list[ObservedElement] | None = None
        dbg: dict = {"provider": "persona_engine", "config_version": cfg.version, "literacy": self.literacy,
                     "digital_skill": self.skill}
        for stage in cfg.pipeline_order:
            if stage == "reading":
                blocks, trunc = apply_reading_budget(blocks, self.literacy, cfg)
                dbg["truncated_blocks"] = [t.__dict__ for t in trunc]
            elif stage == "controls":
                blocks = apply_control_filter_blocks(blocks, self.skill, cfg)
                elements, cd = apply_control_filter(raw, self.skill, cfg, self.hovered)
                dbg["controls"] = cd.__dict__
            elif stage == "vocabulary":
                n = 0
                new_blocks = []
                for b in blocks:
                    if b.kind == "error":            # owned by the error filter
                        new_blocks.append(b)
                        continue
                    t, c = apply_vocabulary(b.text, self.vocab)
                    n += c
                    new_blocks.append(b.model_copy(update={"text": t}))
                blocks = new_blocks
                if elements is not None:
                    fixed = []
                    for e in elements:
                        if e.masked:
                            fixed.append(e)
                            continue
                        t, c = apply_vocabulary(e.visible_text, self.vocab)
                        opts = e.options
                        if opts:
                            res = [apply_vocabulary(o, self.vocab) for o in opts]
                            opts, c2 = [r[0] for r in res], sum(r[1] for r in res)
                            c += c2
                        props = dict(e.properties)
                        if "tooltip" in props:
                            props["tooltip"], c3 = apply_vocabulary(props["tooltip"], self.vocab)
                            c += c3
                        n += c
                        fixed.append(e.model_copy(update={"visible_text": t, "options": opts, "properties": props,
                                                          "masked": e.masked or c > 0}))
                    elements = fixed
                dbg["vocabulary_replaced"] = n
            elif stage == "errors":
                new_blocks = []
                for b in blocks:
                    if b.kind == "error":
                        t = filter_error_text(b.text, self.literacy, cfg)
                        if t:
                            new_blocks.append(b.model_copy(update={"text": t}))
                    else:
                        new_blocks.append(b)
                blocks = new_blocks
        if elements is None:  # pipeline without a controls stage: normal accessible view
            elements = full_observation(raw, step, 0).elements
        forced = None
        global_left = max(0, global_budget - (step - 1))
        budget_left = min(global_left, self.patience.steps_left()) if "patience" in cfg.pipeline_order else global_left
        if "patience" in cfg.pipeline_order and self.patience.exhausted:
            forced = GiveUp(name="give_up", reason=cfg.forced_give_up_reason)
        dbg["patience"] = self.patience.summary()
        obs = ConstrainedObservation(page_url=raw.url, elements=elements,
                                     text_blocks=[b.text for b in blocks if b.text.strip()],
                                     step=step, budget_left=budget_left)
        return EngineOutput(obs, forced, dbg)

    def observe(self, page, step: int, global_budget: int) -> EngineOutput:
        raw = extract_raw_page(page)
        self.patience.observe_url(raw.url)
        return self.process(raw, step, global_budget)

    def record_action(self, action: str, target_id: str | None, ok: bool) -> bool:
        self.hovered = {target_id} if (action == "hover" and ok and target_id) else set()
        return self.patience.record_action(action, target_id, ok)

    def hover_allowed(self) -> bool:
        return self.cfg.hover_action_allowed[self.skill]

    def counters(self) -> dict:
        return {"backtracks": self.patience.state.backtracks}
