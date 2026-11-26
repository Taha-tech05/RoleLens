"""Recommendation writer (H3): one interface-level fix per ranked finding (no code-level fixes, proposal 6.8)."""
import json
import re

from pydantic import BaseModel, Field

from .structured import PAGE_TEXT_RULE, ModelFn, ask_json

# Rubric for the >= 50-pair recommendation set; each criterion scored 1-3 by two annotators.
RUBRIC = {
    "specific": "Names the exact element and the exact change (1 = vague, 3 = precise).",
    "actionable": "A designer could apply it without guessing (1 = no, 3 = directly).",
    "addresses_cause": "Fixes the cause in the evidence, not a symptom (1 = no, 3 = yes).",
    "interface_level": "Describes a visible interface change, no code (1 = code/unclear, 3 = purely UI).",
    "no_invented_features": "Uses only what the page already has or a minimal addition (1 = invents, 3 = none).",
}

CODE_LIKE = re.compile(r"```|</?[a-z][a-z0-9]*[\s>]|\bfunction\b|=>|\bonclick\b|\bcss\b|\{[^}]*:[^}]*\}", re.I)


class Recommendation(BaseModel):
    finding_id: str
    change: str = Field(min_length=10, description="One concrete interface change, in plain language")
    rationale: str = Field(min_length=10, description="Why this fixes the problem, citing the evidence")


def build_prompt(finding: dict) -> str:
    return f"""You are a usability expert writing a fix for a web dashboard problem.
{PAGE_TEXT_RULE}

Problem found ({finding.get('category')}, role: {finding.get('role') or 'any'}):
{json.dumps({k: finding.get(k) for k in ('finding_id', 'page', 'element', 'evidence')}, indent=1)}

Write exactly one recommendation:
- Describe one concrete change to what the user sees or does, e.g. "Add the visible label 'Share' next to the share icon".
- Interface level only: no code, HTML, CSS or framework names. We cannot see the source code.
- Do not invent new features; use what the page already offers or the smallest addition.
- Use finding_id "{finding.get('finding_id')}"."""


def _check(finding: dict):
    def check(rec: Recommendation) -> str | None:
        if rec.finding_id != finding.get("finding_id"):
            return "finding_id must match the problem's finding_id"
        if CODE_LIKE.search(rec.change):
            return "the change contains code or markup; describe the interface change in plain language"
        return None
    return check


def write_recommendation(finding: dict, model: ModelFn, screenshot: bytes | None = None) -> Recommendation:
    return ask_json(model, build_prompt(finding), [screenshot] if screenshot else [], Recommendation,
                    _check(finding))
