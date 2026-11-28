"""Outcome checker: success is decided from the FINAL STATE (real page / real DB), never from the path (A5)."""
from __future__ import annotations

from app.schemas.outcome import OutcomeResult
from app.schemas.task import Task
from app.services.outcome_checker.database_checker import check_database
from app.services.outcome_checker.judge_adapter import JudgeClient, JudgeRequest, check_with_judge
from app.services.outcome_checker.text_checker import check_text
from app.services.outcome_checker.url_checker import check_url


class OutcomeChecker:
    def __init__(self, judge: JudgeClient | None = None):
        self.judge = judge

    def check(self, task: Task, page, *, adapter=None, trace: list[dict] | None = None,
              final_screenshots: list[bytes] | None = None) -> OutcomeResult:
        eo = task.expected_outcome
        url = page.url
        if eo.type == "url":
            return check_url(url, eo.value)
        if eo.type == "text":
            return check_text(page.inner_text("body"), url, eo.value)
        if eo.type == "db":
            if adapter is None or adapter.db_engine() is None:
                return OutcomeResult(success=False, outcome_type="db", verification_method="db_query",
                                     evidence={"error": "no database engine available for this dashboard"},
                                     expected_value=eo.value, reason="database verification unavailable")
            return check_database(adapter.db_engine(), adapter.verification_queries(), eo.value)
        if eo.type == "judge":
            if self.judge is None:
                return OutcomeResult(success=False, outcome_type="judge", verification_method="llm_judge:none",
                                     evidence={"error": "no judge configured"}, expected_value=eo.value,
                                     judge_based=True, reason="judge-based outcome but no judge is configured")
            req = JudgeRequest(task={"description": task.description,
                                     "expected_outcome": {"type": "judge", "value": eo.value}},
                               trace=trace or [], final_screenshots=final_screenshots or [page.screenshot()],
                               final_page_text=page.inner_text("body"), final_url=url)
            return check_with_judge(self.judge, req, eo.value)
        raise ValueError(f"unsupported outcome type {eo.type!r}")
