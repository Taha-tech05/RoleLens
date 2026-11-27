"""Agent-found issue attribution (A3 6.7).

A finding is created ONLY when a trace step shows an actual effect: an explicit report_issue, abandonment
(explicit or forced give_up), a back-track, or a failed/confused action. Merely visiting a page never creates one.
Every finding records the exact trace step. The fingerprint is PROVISIONAL (Taha's synthesis owns the final
formula): sha1(role | task | page path | element | issue_type).
"""
from __future__ import annotations

import hashlib
from urllib.parse import urlparse

from app.database.connection import session_scope
from app.database.models import Finding
from app.schemas.trace import TraceStep

EFFECT_PRIORITY = ["reported", "abandon", "backtrack", "failed", "confusion"]


def fingerprint(role: str, task_id: str, page: str, element: str | None, issue_type: str) -> str:
    return hashlib.sha1("|".join([role, task_id, page, element or "", issue_type]).encode()).hexdigest()[:16]


def extract_agent_findings(run_id: str, role: str, task_id: str, steps: list[TraceStep], persist: bool = True) -> list[Finding]:
    out: list[Finding] = []
    last_element: str | None = None
    last_text: str | None = None
    for st in steps:
        if st.target_descriptor:
            last_element, last_text = st.target_descriptor, st.target_text
        relevant = [e for e in EFFECT_PRIORITY if e in st.effects]
        if not relevant:
            continue
        kind = relevant[0]
        page = urlparse(st.page_url or "").path or "/"
        element = st.target_descriptor or last_element
        desc = st.reported_issue or {
            "abandon": "Agent abandoned the task here.", "backtrack": "Agent had to back-track here.",
            "failed": "An action failed here.", "confusion": "Agent produced invalid/confused output here."}[kind]
        evidence = {"issue_type": kind, "description": desc, "trace_step": st.step, "effects": st.effects,
                    "agent_visible_target_text": st.target_text or last_text, "action": st.action,
                    "screenshot_path": st.screenshot_path}
        out.append(Finding(run_id=run_id, source="agent", category="usability", role=role, task_id=task_id, page=page,
                           element=element, evidence=evidence, trace_step_number=st.step,
                           fingerprint=fingerprint(role, task_id, page, element, kind)))
    if persist and out:
        with session_scope() as s:
            s.add_all(out)
    return out
