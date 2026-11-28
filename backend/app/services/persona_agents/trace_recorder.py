"""Trace recording: DB rows + screenshots (A3 6.6)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
from app.database.connection import session_scope
from app.database.models import TraceStepRow
from app.schemas.trace import TraceStep


class TraceRecorder:
    def __init__(self, run_id: str, condition: str, artifacts_dir: str | None = None):
        self.run_id, self.condition = run_id, condition
        self.root = Path(artifacts_dir or get_settings().artifacts_dir)
        self.rel_dir = Path("runs") / run_id
        (self.root / self.rel_dir).mkdir(parents=True, exist_ok=True)
        self.steps: list[TraceStep] = []

    def screenshot(self, page, step: int, before: bool = False) -> str | None:
        rel = self.rel_dir / f"step_{step:03d}{'_before' if before else ''}.png"
        try:
            page.screenshot(path=str(self.root / rel))
            return rel.as_posix()
        except Exception:
            return None

    def record(self, *, step: int, action: str, target_id: str | None, action_input, reasoning: str | None,
               observation: dict | None, screenshot_path: str | None, screenshot_before_path: str | None,
               reported_issue: str | None, validation: dict, execution: dict, effects: list[str],
               engine_debug: dict | None, page_url: str | None, target_text: str | None,
               target_descriptor: str | None = None) -> TraceStep:
        now = datetime.now(timezone.utc)
        with session_scope() as s:
            s.add(TraceStepRow(run_id=self.run_id, condition=self.condition, step_number=step, action=action,
                               target_id=target_id, action_input=action_input, reasoning=reasoning,
                               observation=observation, screenshot_path=screenshot_path,
                               screenshot_before_path=screenshot_before_path, reported_issue=reported_issue,
                               validation=validation, execution=execution, effects=effects,
                               engine_debug=engine_debug, page_url=page_url, target_text=target_text,
                               target_descriptor=target_descriptor, timestamp=now))
        ts = TraceStep(run_id=self.run_id, condition=self.condition, step=step, action=action, target_id=target_id,
                       screenshot_path=screenshot_path, reasoning=reasoning, reported_issue=reported_issue,
                       timestamp=now, action_input=action_input, observation=observation,
                       screenshot_before_path=screenshot_before_path, validation=validation, execution=execution,
                       effects=effects, page_url=page_url, target_text=target_text,
                       target_descriptor=target_descriptor)
        self.steps.append(ts)
        return ts
