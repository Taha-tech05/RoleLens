"""DEVELOPMENT MOCK "brain" - NOT a language model, NOT research evidence.

A deterministic script-follower used by the mock LLM provider so the whole pipeline (agent loop,
persona engine, runner, statistics) can be exercised without an API key. It performs the next step of a
per-task script by locating elements through the visible text it was GIVEN in the observation, so a
constrained (C3) observation naturally makes it fail where a full one succeeds. Results produced with it
must never be reported as findings about LLM behaviour; run records carry llm_provider="mock".
"""
from __future__ import annotations

import json
import re
from typing import Callable

# script step: ("click", text) | ("type", label_text, value) | ("select", label_text, option) | ("hover", text) | ("finish",)
Script = list[tuple]


def make_script_handler(scripts: dict[str, Script]) -> Callable[[str, list[dict]], str]:
    def handler(system: str, messages: list[dict]) -> str:
        user = messages[-1]["content"]
        task_id = re.search(r'<task id="([^"]+)"', user).group(1)
        history = json.loads(re.search(r"<history>(.*?)</history>", user, re.S).group(1))
        obs = json.loads(re.search(r"<untrusted_page_data>\n(.*?)\n</untrusted_page_data>", user, re.S).group(1))
        script = scripts.get(task_id, [("finish",)])
        ok_steps = [h for h in history if h.get("ok") and h.get("action") != "report_issue"]
        idx = len(ok_steps)
        if idx >= len(script):
            return _reply("Script complete.", {"name": "finish"})
        step = script[idx]
        if step[0] == "finish":
            return _reply("All steps done.", {"name": "finish"})
        fails_here = _trailing_fails(history)
        reported = any(h.get("action") == "report_issue" for h in history)
        if fails_here >= 2:
            if not reported:
                return _reply("I cannot get this to work.", {"name": "report_issue",
                              "description": f"Could not complete step '{step[0]} {step[1]}'."})
            return _reply("Stuck.", {"name": "give_up", "reason": "cannot proceed"})
        needle = step[1].lower()
        target = next((e for e in obs["elements"] if needle in e["visible_text"].lower()), None)
        if target is None:
            if not reported:
                return _reply(f"I cannot find anything for '{step[1]}'.",
                              {"name": "report_issue", "description": f"Could not find a control for '{step[1]}'."})
            return _reply("Nothing suitable on this page.", {"name": "give_up", "reason": f"cannot find {step[1]}"})
        if step[0] == "click":
            a = {"name": "click", "id": target["id"]}
        elif step[0] == "hover":
            a = {"name": "hover", "id": target["id"]}
        elif step[0] == "type":
            a = {"name": "type", "id": target["id"], "text": step[2]}
        elif step[0] == "select":
            a = {"name": "select", "id": target["id"], "value": step[2]}
        else:
            a = {"name": "finish"}
        return _reply(f"Next: {step[0]} {step[1] if len(step) > 1 else ''}", a)
    return handler


def _trailing_fails(history: list[dict]) -> int:
    n = 0
    for h in reversed(history):
        if h.get("action") == "report_issue":
            continue
        if h.get("ok"):
            break
        n += 1
    return n


def _reply(reasoning: str, action: dict) -> str:
    return json.dumps({"reasoning": reasoning, "action": action})
