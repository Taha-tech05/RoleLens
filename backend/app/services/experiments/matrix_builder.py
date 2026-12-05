"""Build the experiment run matrix for REAL dashboards from the tasks and personas stored in the database (A6).

Dashboards -> roles -> tasks come from the `tasks` table (loaded by scripts/load_tasks.py); the low/high personas must
already exist in `personas` (scripts/load_personas.py). Nothing is invented: if a task or persona is missing the
builder raises with an explicit list instead of silently shrinking the design.
"""
from __future__ import annotations

from app.database.connection import session_scope
from app.database.models import Persona as PersonaRow, Task as TaskRow
from app.schemas.run import ConditionLevel, RunMatrixConfig


class MatrixError(ValueError):
    pass


def build_real_matrix(dashboards: list[str], *, seed: int, name: str, repetitions: int = 3,
                      tasks_per_role: int | None = None, levels: tuple[str, ...] = ("low", "high"),
                      persona_config_version: str | None = None, custom_persona: bool = False) -> RunMatrixConfig:
    roles: dict[str, list[str]] = {}
    tasks: dict[str, list[str]] = {}
    problems: list[str] = []
    with session_scope() as s:
        for dash in dashboards:
            rows = s.query(TaskRow).filter(TaskRow.dashboard == dash).order_by(TaskRow.task_id).all()
            if not rows:
                problems.append(f"no tasks loaded for dashboard {dash!r} (run scripts/load_tasks.py)")
                continue
            by_role: dict[str, list[str]] = {}
            for r in rows:
                by_role.setdefault(r.role, []).append(r.task_id)
            roles[dash] = sorted(by_role)
            for role, ids in by_role.items():
                if tasks_per_role is not None and len(ids) < tasks_per_role:
                    problems.append(f"{dash}/{role}: only {len(ids)} tasks, expected {tasks_per_role}")
                tasks[f"{dash}/{role}"] = ids[:tasks_per_role] if tasks_per_role else ids
                if custom_persona:   # the owner described this user: compare generic agent, prompt-only and enforced persona
                    mine = [p for p in s.query(PersonaRow).filter(PersonaRow.role == role, PersonaRow.persona_id.like("custom-%")).all()
                            if p.dashboard in (dash, None) and p.confirmed_by_owner]
                    if not mine:
                        problems.append(f"no confirmed described persona for {dash}/{role}")
                    continue
                for lvl in levels:
                    found = [p for p in s.query(PersonaRow).filter(PersonaRow.role == role, PersonaRow.literacy == lvl,
                                                                    PersonaRow.digital_skill == lvl).all()
                             if p.dashboard in (dash, None) and p.confirmed_by_owner]
                    if not found:
                        problems.append(f"no owner-confirmed {lvl}/{lvl} persona for {dash}/{role} "
                                        f"(run scripts/load_personas.py)")
    if problems:
        raise MatrixError("; ".join(problems))
    extra = {}
    if custom_persona:
        extra["configurations"] = [ConditionLevel(condition="C1", level=None), ConditionLevel(condition="C2", level="custom"),
                                   ConditionLevel(condition="C3", level="custom")]
    return RunMatrixConfig(name=name, seed=seed, dashboards=dashboards, roles=roles, tasks=tasks,
                           repetitions=repetitions, persona_config_version=persona_config_version, **extra)
