"""Autonomous browser persona agent (A3).

Loop: observe -> (forced give-up?) -> LLM picks ONE action -> validate (retry once) -> execute -> screenshot
-> record trace -> update budgets. The agent's ONLY view of the page is the observation returned by the
observation provider (full view for C1/C2, Persona Engine for C3).

Invalid-output policy (documented): the model gets ONE retry with the validation error. If the retry is also
invalid, the failure is recorded as a trace step (action="invalid", effects=["confusion"]) and the run STOPS
with termination_reason="invalid_output". An invalid action is never executed.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.actions import ELEMENT_ACTIONS, AgentTurn, GiveUp
from app.schemas.persona import PersonaSpec
from app.schemas.task import Task
from app.services.llm.client import LLMClient
from app.services.persona_agents import action_executor as ax
from app.services.persona_agents.observation_builder import resolve_element
from app.services.persona_agents.prompts import AGENT_PROMPT_VERSION, build_system_prompt, build_user_message
from app.services.persona_agents.trace_recorder import TraceRecorder
from app.services.persona_engine.engine import ObservationProvider

log = get_logger("rolelens.agent")


@dataclass
class AgentResult:
    termination_reason: str          # finish | give_up | forced_give_up | step_budget | token_budget | invalid_output
    steps: int
    backtracks: int
    abandoned: bool
    total_tokens: int
    total_cost: float | None
    llm_seconds: float
    trace: list = field(default_factory=list)


def _parse_turn(text: str) -> AgentTurn:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("reply contains no JSON object")
    return AgentTurn.model_validate(json.loads(m.group(0)))


_DESCRIBE_JS = ("e => { const a = n => e.getAttribute(n); return e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + "
                "(a('href') ? `[href=\"${a('href')}\"]` : '') + (a('name') ? `[name=\"${a('name')}\"]` : '') + "
                "(a('aria-label') ? `[aria-label=\"${a('aria-label')}\"]` : ''); }")


def _describe(handle) -> str | None:
    """Real-DOM descriptor of the target, stored for researchers/findings only (never shown to the agent)."""
    try:
        return handle.evaluate(_DESCRIBE_JS)
    except Exception:
        return None


class PersonaAgent:
    def __init__(self, llm: LLMClient, provider: ObservationProvider, condition: str, persona: PersonaSpec | None,
                 step_budget: int | None = None, token_budget: int | None = None):
        s = get_settings()
        self.llm, self.provider, self.condition, self.persona = llm, provider, condition, persona
        self.step_budget = step_budget or s.step_budget            # 35, identical for all conditions
        self.token_budget = token_budget or s.run_token_budget     # identical for all conditions
        self.system = build_system_prompt(condition, persona)

    def _ask(self, task: Task, history: list[dict], obs, run_id: str, attempt: int, tally: dict):
        """Ask the model; validate; retry ONCE on invalid output. Returns (turn|None, validation dict, reasoning_raw)."""
        user = build_user_message(task, history, obs)
        messages = [{"role": "user", "content": user}]
        val = {"valid": False, "attempts": 0, "errors": []}
        for attempt_no in (1, 2):
            val["attempts"] = attempt_no
            r = self.llm.complete(system=self.system, messages=messages, component=f"persona_agent.{self.condition}",
                                  run_id=run_id, attempt=attempt, prompt_version=f"{AGENT_PROMPT_VERSION}.{self.condition}")
            tally["tokens"] += r.input_tokens + r.output_tokens
            tally["cost"] = None if (r.cost_usd is None or tally["cost"] is None) else tally["cost"] + r.cost_usd
            tally["latency"] += r.latency_ms / 1000
            try:
                turn = _parse_turn(r.text)
                err = ax.validate_target(turn.action, obs)
                if err:
                    raise ValueError(err)
                val["valid"] = True
                return turn, val
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                msg = str(exc)[:300]
                val["errors"].append(msg)
                messages = [{"role": "user", "content": user},
                            {"role": "assistant", "content": r.text[:800]},
                            {"role": "user", "content": f"Your previous reply was rejected: {msg}. "
                                                        f"Reply again with valid JSON and one valid action."}]
        return None, val

    def run(self, page, task: Task, run_id: str, attempt: int = 1) -> AgentResult:
        rec = TraceRecorder(run_id, self.condition)
        history: list[dict] = []
        tally = {"tokens": 0, "cost": 0.0, "latency": 0.0}
        backtracks = 0
        reason = "step_budget"
        abandoned = False
        max_steps = min(self.step_budget, task.max_steps)

        for step in range(1, max_steps + 1):
            out = self.provider.observe(page, step, max_steps)
            obs = out.observation
            obs_dump = obs.model_dump()
            url = obs.page_url

            # ---- forced give-up (patience budget): decided by code, the model is not consulted ----
            if out.forced_action is not None:
                shot = rec.screenshot(page, step)
                rec.record(step=step, action="give_up", target_id=None, action_input={"reason": out.forced_action.reason},
                           reasoning="Forced by Persona Engine patience budget.", observation=obs_dump,
                           screenshot_path=shot, screenshot_before_path=None, reported_issue=None,
                           validation={"valid": True, "forced": True, "attempts": 0, "errors": []},
                           execution={"ok": True, "message": "forced give_up"}, effects=["abandon", "forced"],
                           engine_debug=out.debug, page_url=url, target_text=None)
                reason, abandoned = "forced_give_up", True
                break

            if tally["tokens"] >= self.token_budget:
                reason = "token_budget"
                break

            turn, val = self._ask(task, history, obs, run_id, attempt, tally)
            if turn is None:                                   # second invalid output: record + stop, never execute
                shot = rec.screenshot(page, step)
                rec.record(step=step, action="invalid", target_id=None, action_input=None, reasoning=None,
                           observation=obs_dump, screenshot_path=shot, screenshot_before_path=None,
                           reported_issue=None, validation=val, execution={"ok": False, "message": "not executed"},
                           effects=["confusion", "failed"], engine_debug=out.debug, page_url=url, target_text=None)
                reason = "invalid_output"
                break

            action = turn.action
            name = action.name
            target_id = getattr(action, "id", None)
            target_text = next((e.visible_text for e in obs.elements if e.id == target_id), None)
            handle = resolve_element(page, target_id) if name in ELEMENT_ACTIONS else None
            before = None
            descriptor = _describe(handle) if handle is not None else None
            if handle is not None:
                ax.outline(handle)
                before = rec.screenshot(page, step, before=True)
                ax.remove_outline(handle)

            res = ax.execute(page, action, obs, self.provider, handle)
            counted_backtrack = self.provider.record_action(name, target_id, res.ok)
            if counted_backtrack:
                backtracks += 1

            effects = list(res.effects)
            if counted_backtrack and "backtrack" not in effects:
                effects.append("backtrack")
            if val["attempts"] > 1:
                effects.append("confusion")
            reported = None
            if name == "report_issue":
                reported = action.description
                effects.append("reported")
            if name == "give_up":
                effects.append("abandon")
                abandoned = True

            # post-action screenshot (target re-outlined if it still exists, e.g. non-navigating actions)
            after_handle = None
            if handle is not None:
                try:
                    after_handle = handle if handle.is_visible() else None
                except Exception:
                    after_handle = None
            if after_handle is not None:
                ax.outline(after_handle)
            shot = rec.screenshot(page, step)
            if after_handle is not None:
                ax.remove_outline(after_handle)

            payload = {k: v for k, v in action.model_dump().items() if k not in ("name", "id")}
            rec.record(step=step, action=name, target_id=target_id, action_input=payload or None,
                       reasoning=turn.reasoning, observation=obs_dump, screenshot_path=shot,
                       screenshot_before_path=before, reported_issue=reported, validation=val,
                       execution={"ok": res.ok, "message": res.message, "url_after": res.url_after},
                       effects=effects, engine_debug=out.debug, page_url=url, target_text=target_text,
                       target_descriptor=descriptor)
            history.append({"step": step, "action": name, "target": target_text, "ok": res.ok,
                            **({} if res.ok else {"result": res.message})})

            if name == "finish":
                reason = "finish"
                break
            if name == "give_up":
                reason = "give_up"
                break
        else:
            reason = "step_budget"

        return AgentResult(termination_reason=reason, steps=len(rec.steps), backtracks=backtracks,
                           abandoned=abandoned, total_tokens=tally["tokens"], total_cost=tally["cost"],
                           llm_seconds=tally["latency"], trace=rec.steps)
