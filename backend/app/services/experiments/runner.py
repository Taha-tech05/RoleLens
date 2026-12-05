"""Experiment runner (A6): reset -> agent -> outcome -> store, resumable and reproducible."""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Callable, Protocol

from sqlalchemy import func

from app.core.config import get_settings
from app.core.logging import get_logger
from app.database.connection import session_scope
from app.database.models import Experiment, LLMCall, Persona as PersonaRow, Run, Task as TaskRow
from app.schemas.persona import PersonaSpec
from app.schemas.task import ExpectedOutcome, Task
from app.services.browser.dashboard_adapter import get_dashboard
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.experiments import scheduler
from app.services.llm.client import LLMClient
from app.services.outcome_checker.checker import OutcomeChecker
from app.services.outcome_checker.judge_adapter import default_judge
from app.services.persona_agents.findings import extract_agent_findings
from app.services.persona_agents.persona_agent import PersonaAgent
from app.services.persona_engine.config import PersonaEngineConfig
from app.services.persona_engine.engine import FullObservationProvider, PersonaEngine
from app.services.persona_engine.freeze import load_config
from app.services.reset.reset_manager import ResetManager

log = get_logger("rolelens.runner")


class TaskProvider(Protocol):
    def get(self, task_id: str) -> Task: ...


class PersonaProvider(Protocol):
    def get(self, dashboard: str, role: str, level: str) -> PersonaSpec: ...


class DbTaskProvider:
    """Reads tasks from the `tasks` table (filled by Taha's setup API or the dev fixture loader)."""
    def get(self, task_id: str) -> Task:
        with session_scope() as s:
            r = s.get(TaskRow, task_id)
            if r is None:
                raise KeyError(f"task {task_id!r} not found")
            return Task(task_id=r.task_id, dashboard=r.dashboard, role=r.role, description=r.description,
                        expected_outcome=ExpectedOutcome(type=r.expected_outcome_type, value=r.expected_outcome_value),
                        max_steps=r.max_steps)


CUSTOM_LEVEL = "custom"


class DbPersonaProvider:
    def get(self, dashboard: str, role: str, level: str) -> PersonaSpec:
        with session_scope() as s:
            q = s.query(PersonaRow).filter(PersonaRow.role == role, PersonaRow.literacy == level,
                                           PersonaRow.digital_skill == level)
            if level == CUSTOM_LEVEL:   # a person described by the owner (any literacy / digital-skill combination)
                q = s.query(PersonaRow).filter(PersonaRow.role == role, PersonaRow.persona_id.like("custom-%"))
            rows = [r for r in q.all() if r.dashboard in (dashboard, None)]
            if not rows:
                raise KeyError(f"no persona for {dashboard}/{role}/{level}")
            r = sorted(rows, key=lambda x: x.dashboard is None)[0]   # dashboard-specific first
            return PersonaSpec(persona_id=r.persona_id, role=r.role, literacy=r.literacy, digital_skill=r.digital_skill,
                               constraints=r.constraints or [], narrative=r.narrative,
                               confirmed_by_owner=r.confirmed_by_owner, dashboard=r.dashboard)


class ExperimentRunner:
    def __init__(self, pw: PlaywrightManager, llm: LLMClient, *, task_provider: TaskProvider | None = None,
                 persona_provider: PersonaProvider | None = None, checker: OutcomeChecker | None = None,
                 adapter_lookup: Callable = get_dashboard, max_attempts: int = 2, allow_unfrozen_config: bool = False,
                 persona_config_version: str | None = None, config_dir=None):
        self.pw, self.llm = pw, llm
        self.reset_manager = ResetManager(pw, adapter_lookup)
        self.lookup = adapter_lookup
        self.tasks = task_provider or DbTaskProvider()
        self.personas = persona_provider or DbPersonaProvider()
        self.checker = checker or OutcomeChecker(judge=default_judge(llm))
        self.max_attempts = max_attempts
        self.allow_unfrozen = allow_unfrozen_config
        self.config_dir = config_dir
        self.config_version = persona_config_version
        self.after_agent_hook: Callable[[Run], None] | None = None   # test hook (crash simulation)
        # Fail early: a full experiment must use a FROZEN persona-engine configuration.
        self.engine_cfg: PersonaEngineConfig = load_config(persona_config_version, config_dir=config_dir,
                                                           require_frozen=not allow_unfrozen_config)

    @classmethod
    def from_settings(cls, **kw) -> "ExperimentRunner":
        return cls(PlaywrightManager().start(), LLMClient(), **kw)

    # ------------------------------------------------------------------ main loop
    def run(self, experiment_id: str, limit: int | None = None) -> dict:
        recovered = scheduler.recover_incomplete(experiment_id)
        with session_scope() as s:
            e = s.get(Experiment, experiment_id)
            e.status = "running"
        done = 0
        cap = get_settings().experiment_cost_cap_usd
        stopped_by_cap = False
        while limit is None or done < limit:
            if cap and self.spent_usd(experiment_id) >= cap:    # spend guard: stop cleanly, the run list stays resumable
                stopped_by_cap = True
                log.warning("cost_cap_reached", extra={"experiment_id": experiment_id, "cap_usd": cap})
                break
            with session_scope() as s:
                nxt = scheduler.next_pending(s, experiment_id)
                run_id = nxt.run_id if nxt else None
            if run_id is None:
                break
            self._execute(run_id)
            done += 1
        c = scheduler.counts(experiment_id)
        with session_scope() as s:
            e = s.get(Experiment, experiment_id)
            e.status = "completed" if not (c.get("pending") or c.get("running")) else "partial"
        return {"experiment_id": experiment_id, "executed": done, "recovered_running": recovered, "counts": c,
                "stopped_by_cost_cap": stopped_by_cap, "spent_usd": round(self.spent_usd(experiment_id), 5)}

    @staticmethod
    def spent_usd(experiment_id: str) -> float:
        """Model spend so far for this experiment (all attempts, priced calls only)."""
        with session_scope() as s:
            v = (s.query(func.sum(LLMCall.cost_usd)).join(Run, Run.run_id == LLMCall.run_id)
                 .filter(Run.experiment_id == experiment_id).scalar())
        return float(v or 0.0)

    def _execute(self, run_id: str) -> None:
        attempt = scheduler.claim(run_id)
        try:
            self.execute_run(run_id, attempt)
        except Exception as exc:    # BaseException (crash/KeyboardInterrupt) deliberately propagates: run stays 'running'
            log.error("run_failed", extra={"run_id": run_id}, exc_info=exc)
            scheduler.fail(run_id, f"{type(exc).__name__}: {exc}", self.max_attempts)

    # ------------------------------------------------------------------ one run
    def execute_run(self, run_id: str, attempt: int) -> None:
        t0 = time.perf_counter()
        with session_scope() as s:
            r = s.get(Run, run_id)
            spec = dict(dashboard=r.dashboard, role=r.role, task_id=r.task_id, condition=r.condition,
                        level=r.literacy_level, experiment_id=r.experiment_id)
        task = self.tasks.get(spec["task_id"])                                   # 1. load config
        persona = None
        if spec["condition"] in ("C2", "C3"):
            persona = self.personas.get(spec["dashboard"], spec["role"], spec["level"])
        reset = self.reset_manager.reset(spec["dashboard"], role=spec["role"], run_id=run_id)   # 2-5. reset + hash
        adapter = self.lookup(spec["dashboard"])
        try:
            if spec["condition"] == "C3":                                        # 7. select condition
                provider = PersonaEngine(self.engine_cfg, persona.literacy, persona.digital_skill)
            else:
                provider = FullObservationProvider()
            agent = PersonaAgent(self.llm, provider, spec["condition"], persona)
            result = agent.run(reset.page, task, run_id, attempt)                # 8. execute agent
            if self.after_agent_hook:
                self.after_agent_hook(Run(run_id=run_id))
            trace_dicts = [{"step": t.step, "action": t.action, "target_id": t.target_id, "reasoning": t.reasoning}
                           for t in result.trace]
            if hasattr(self.checker.judge, "run_id"):
                self.checker.judge.run_id = run_id                                # judge LLM calls log under this run
            outcome = self.checker.check(task, reset.page, adapter=adapter, trace=trace_dicts)   # 9. outcome
            if outcome is None or outcome.outcome_type is None:
                raise RuntimeError("no valid outcome produced; run cannot be completed")
        finally:
            reset.close()
        extract_agent_findings(run_id, spec["role"], spec["task_id"], result.trace)
        with session_scope() as s:                                               # 10-12. store everything
            cost = s.query(func.sum(LLMCall.cost_usd)).filter(LLMCall.run_id == run_id, LLMCall.attempt == attempt).scalar()
            unknown = s.query(func.count()).filter(LLMCall.run_id == run_id, LLMCall.attempt == attempt,
                                                   LLMCall.cost_usd.is_(None)).scalar()
            r = s.get(Run, run_id)
            r.success, r.outcome_type, r.judge_based = outcome.success, outcome.outcome_type, outcome.judge_based
            r.outcome = outcome.model_dump(mode="json")
            r.termination_reason, r.total_steps = result.termination_reason, result.steps
            r.backtracks, r.abandoned = result.backtracks, result.abandoned
            r.total_cost = None if unknown else (cost or 0.0)
            r.total_tokens = result.total_tokens
            r.total_latency = round(time.perf_counter() - t0, 3)
            r.persona = persona.model_dump() if persona else None
            r.persona_config_version = self.engine_cfg.version
            r.persona_config = self.engine_cfg.model_dump() if spec["condition"] == "C3" else None
            r.llm_provider, r.llm_model = self.llm.provider.name, self.llm.model
            r.llm_model_version = self.llm.settings.llm_model_version
            r.completed_at = datetime.now(timezone.utc)
            r.status = "completed"                                               # only reached with a valid outcome
