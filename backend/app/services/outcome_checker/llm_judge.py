"""LLM judge fallback (H4): decides task success only when no end-state check exists in code.

Every verdict it returns is marked judge_based; accuracy and Cohen's kappa are measured against
Ali's code-checked judge set (judge_agreement below).
"""
import json

from pydantic import BaseModel, Field

from app.services.llm.structured import PAGE_TEXT_RULE, ModelFn, ask_json


class JudgeVerdict(BaseModel):
    success: bool
    reason: str = Field(min_length=10)
    evidence_step: int | None = Field(None, description="Trace step that shows the outcome, if any")
    judge_based: bool = True


def build_prompt(task: dict, trace: list[dict]) -> str:
    steps = [{k: s.get(k) for k in ("step", "action", "target_id", "reasoning")} for s in trace[-12:]]
    return f"""You judge whether a web task was completed, using only the evidence below.
{PAGE_TEXT_RULE}

Task: {task.get('description')}
Expected outcome: {json.dumps(task.get('expected_outcome'))}
Last steps of the agent (the agent's own claims are not evidence of success):
{json.dumps(steps, indent=1)}

The attached screenshots are the final screens, oldest first.
Decide success only from what the final screens show about the expected outcome.
If the screens do not show the outcome clearly, answer success = false and say what is missing."""


def judge_task(task: dict, trace: list[dict], final_screenshots: list[bytes], model: ModelFn) -> JudgeVerdict:
    def check(v: JudgeVerdict) -> str | None:
        steps = {s.get("step") for s in trace}
        if v.evidence_step is not None and v.evidence_step not in steps:
            return f"evidence_step {v.evidence_step} is not a step in the trace"
        return None
    verdict = ask_json(model, build_prompt(task, trace), final_screenshots[-3:], JudgeVerdict, check)
    verdict.judge_based = True
    return verdict


def judge_agreement(predicted: list[bool], gold: list[bool]) -> dict:
    """Accuracy and Cohen's kappa of judge verdicts vs code-checked ground truth."""
    if len(predicted) != len(gold) or not gold:
        raise ValueError("need two equal-length, non-empty lists")
    n = len(gold)
    agree = sum(p == g for p, g in zip(predicted, gold)) / n
    p_yes, g_yes = sum(predicted) / n, sum(gold) / n
    chance = p_yes * g_yes + (1 - p_yes) * (1 - g_yes)
    kappa = 1.0 if chance == 1 else (agree - chance) / (1 - chance)
    return {"n": n, "accuracy": agree, "kappa": kappa}
