"""Run-matrix generation and seeded randomisation (A6 9.1/9.2).

Design: dashboards x roles x tasks x {C1, C2-low, C2-high, C3-low, C3-high} x 3 repetitions
(2 x 2 x 5 x 5 x 3 = 300). Order is a seeded shuffle of a CANONICALLY SORTED list, so the same config + seed
always reconstructs the same order. Conditions are interleaved by the shuffle (never all C1 first).
"""
from __future__ import annotations

import random

from app.schemas.run import RunMatrixConfig, RunSpec


def run_key(dashboard: str, role: str, task_id: str, condition: str, level: str | None, repetition: int) -> str:
    return f"{dashboard}|{role}|{task_id}|{condition}|{level or 'none'}|{repetition}"


def generate_run_specs(cfg: RunMatrixConfig) -> list[RunSpec]:
    specs: list[RunSpec] = []
    for dash in cfg.dashboards:
        for role in cfg.roles[dash]:
            for task_id in cfg.tasks[f"{dash}/{role}"]:
                for conf in cfg.configurations:
                    for rep in range(1, cfg.repetitions + 1):
                        specs.append(RunSpec(run_key=run_key(dash, role, task_id, conf.condition, conf.level, rep),
                                             dashboard=dash, role=role, task_id=task_id, condition=conf.condition,
                                             level=conf.level, repetition=rep))
    return sorted(specs, key=lambda s: s.run_key)


def randomize(specs: list[RunSpec], seed: int) -> list[RunSpec]:
    rng = random.Random(seed)
    shuffled = sorted(specs, key=lambda s: s.run_key)
    rng.shuffle(shuffled)
    return [s.model_copy(update={"order_index": i}) for i, s in enumerate(shuffled)]


def build_ordered_runs(cfg: RunMatrixConfig) -> list[RunSpec]:
    return randomize(generate_run_specs(cfg), cfg.seed)
