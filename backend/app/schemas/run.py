"""Run / experiment configuration schemas."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Condition = Literal["C1", "C2", "C3"]


class RunSpec(BaseModel):
    run_key: str
    dashboard: str
    role: str
    task_id: str
    condition: Condition
    level: str | None  # low | high | medium | None for C1
    repetition: int
    order_index: int = 0


class ConditionLevel(BaseModel):
    condition: Condition
    level: str | None


class RunMatrixConfig(BaseModel):
    """Everything needed to reconstruct an experiment's run list."""
    name: str = "primary"
    seed: int = 1234
    dashboards: list[str]
    roles: dict[str, list[str]]            # dashboard -> roles
    tasks: dict[str, list[str]]            # "dashboard/role" -> task ids
    configurations: list[ConditionLevel] = Field(default_factory=lambda: [
        ConditionLevel(condition="C1", level=None),
        ConditionLevel(condition="C2", level="low"),
        ConditionLevel(condition="C2", level="high"),
        ConditionLevel(condition="C3", level="low"),
        ConditionLevel(condition="C3", level="high"),
    ])
    repetitions: int = 3
    step_budget: int = 35
    persona_config_version: str | None = None
