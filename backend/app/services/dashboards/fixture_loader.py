"""Loads the SYNTHETIC development fixture (dashboard, tasks, personas, mock LLM) so everything runs without
Taha's/Hasan's components or an API key. Clearly labelled: nothing here is a teammate deliverable."""
from __future__ import annotations

from pathlib import Path

from app.api.routes.tasks import upsert_task
from app.database.connection import session_scope
from app.database.models import Persona as PersonaRow
from app.schemas.run import RunMatrixConfig
from app.services.browser.dashboard_adapter import register_dashboard
from app.services.dashboards.synthetic_clinic import (DASHBOARD, FIXTURE_SCRIPTS, SyntheticClinicAdapter,
                                                      fixture_personas, fixture_tasks)
from app.services.llm.client import LLMClient
from app.services.llm.providers.mock import MockProvider
from app.services.persona_agents.mock_policy import make_script_handler


def load_fixture(work_dir: str | Path) -> SyntheticClinicAdapter:
    adapter = SyntheticClinicAdapter(work_dir)
    adapter.ensure_running()
    register_dashboard(adapter)
    with session_scope() as s:
        for t in fixture_tasks():
            upsert_task(s, t)
        for p in fixture_personas():
            s.merge(PersonaRow(persona_id=p.persona_id, dashboard=p.dashboard, role=p.role, literacy=p.literacy,
                               digital_skill=p.digital_skill, constraints=p.constraints, narrative=p.narrative,
                               confirmed_by_owner=p.confirmed_by_owner))
    return adapter


def make_mock_llm() -> LLMClient:
    """LLM client backed by the DEV mock policy (script follower). NOT a language model."""
    return LLMClient(provider=MockProvider(handler=make_script_handler(FIXTURE_SCRIPTS)))


def fixture_matrix(seed: int = 1234, repetitions: int = 3, name: str = "fixture") -> RunMatrixConfig:
    tasks = {f"{DASHBOARD}/patient": ["SYN-P1", "SYN-P2", "SYN-P3"], f"{DASHBOARD}/doctor": ["SYN-D1", "SYN-D2"]}
    return RunMatrixConfig(name=name, seed=seed, dashboards=[DASHBOARD],
                           roles={DASHBOARD: ["patient", "doctor"]}, tasks=tasks, repetitions=repetitions)
