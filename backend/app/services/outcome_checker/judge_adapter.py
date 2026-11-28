"""Adapter to Hasan's LLM judge (H4). We do NOT implement the judge; we only call it and record its verdict.

Hasan's module exposes   judge_task(task: dict, trace: list[dict], final_screenshots: list[bytes], model) -> JudgeVerdict
with model(prompt, images) -> text. `HasanJudgeAdapter` wires that function to RoleLens' shared LLM client so the
calls are logged. `MockJudge` is a development stand-in and is clearly labelled as such.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol

from app.schemas.outcome import OutcomeResult
from app.services.llm.structured import StructuredOutputError


@dataclass
class JudgeRequest:
    task: dict                          # {"description", "expected_outcome": {...}}
    trace: list[dict]                   # [{"step","action","target_id","reasoning"}...]
    final_screenshots: list[bytes] = field(default_factory=list)
    final_page_text: str = ""
    final_url: str = ""


@dataclass
class JudgeResult:
    success: bool
    reason: str
    evidence_step: int | None = None


class JudgeClient(Protocol):
    name: str
    def judge(self, req: JudgeRequest) -> JudgeResult: ...


class MockJudge:
    """DEVELOPMENT MOCK - substring check of the criteria against final page text. Not Hasan's judge."""
    name = "mock_judge"

    def judge(self, req: JudgeRequest) -> JudgeResult:
        criteria = str(req.task.get("expected_outcome", {}).get("value", {}).get("criteria", "")
                       if isinstance(req.task.get("expected_outcome", {}).get("value"), dict)
                       else req.task.get("expected_outcome", {}).get("value", ""))
        ok = bool(criteria) and criteria.lower() in req.final_page_text.lower()
        return JudgeResult(ok, "mock judge: criteria text found on final page" if ok
                           else "mock judge: criteria text not found on final page")


class HasanJudgeAdapter:
    """Calls Hasan's `judge_task` through the shared LLM client."""
    name = "hasan_llm_judge"

    def __init__(self, judge_task: Callable[..., Any], llm_client, run_id: str | None = None):
        self.judge_task, self.llm, self.run_id = judge_task, llm_client, run_id

    def _model(self, prompt: str, images: list[bytes]) -> str:
        return self.llm.complete(system="You are a careful judge.", messages=[{"role": "user", "content": prompt}],
                                 component="outcome_judge", run_id=self.run_id, images=images).text

    def judge(self, req: JudgeRequest) -> JudgeResult:
        v = self.judge_task(req.task, req.trace, req.final_screenshots, self._model)
        return JudgeResult(bool(v.success), v.reason, getattr(v, "evidence_step", None))


def default_judge(llm_client) -> JudgeClient | None:
    """Hasan's LLM judge when a real model is configured; on the mock provider judge outcomes fail closed."""
    if llm_client is None or llm_client.provider.name == "mock":
        return None
    from app.services.outcome_checker.llm_judge import judge_task
    return HasanJudgeAdapter(judge_task, llm_client)


def check_with_judge(judge: JudgeClient, req: JudgeRequest, expected: Any) -> OutcomeResult:
    try:
        r = judge.judge(req)
    except (StructuredOutputError, RuntimeError) as exc:  # bad reply after retries or failed LLM call; bugs still raise
        return OutcomeResult(success=False, outcome_type="judge", verification_method=f"llm_judge:{judge.name}",
                             evidence={"error": str(exc)[:300]}, expected_value=expected, judge_based=True,
                             reason="judge failed to return a valid verdict")
    return OutcomeResult(success=r.success, outcome_type="judge", verification_method=f"llm_judge:{judge.name}",
                         evidence={"final_url": req.final_url, "judge": judge.name, "evidence_step": r.evidence_step,
                                   "judge_reason": r.reason}, actual_value=None, expected_value=expected,
                         judge_based=True, reason=r.reason)
