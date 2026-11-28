"""Real-dashboard matrix building from DB tasks/personas (A6)."""
import pytest

from app.api.routes.tasks import upsert_task
from app.database.connection import session_scope
from app.database.models import Persona as PersonaRow
from app.schemas.task import ExpectedOutcome, Task
from app.services.experiments.matrix_builder import MatrixError, build_real_matrix
from app.services.experiments.randomizer import generate_run_specs


def seed(dash="dx", roles=("r1", "r2"), n=5, personas=True, confirmed=True):
    with session_scope() as s:
        for role in roles:
            for i in range(1, n + 1):
                upsert_task(s, Task(task_id=f"{dash}-{role}-{i}", dashboard=dash, role=role, description="d",
                                    expected_outcome=ExpectedOutcome(type="url", value="/x")))
            if personas:
                for lvl in ("low", "high"):
                    s.merge(PersonaRow(persona_id=f"{dash}-{role}-{lvl}", dashboard=dash, role=role, literacy=lvl,
                                       digital_skill=lvl, constraints=[], narrative="n", confirmed_by_owner=confirmed))


def test_two_dashboards_give_the_300_run_design(db):
    seed("da"); seed("dbb")
    cfg = build_real_matrix(["da", "dbb"], seed=1, name="primary", tasks_per_role=5)
    assert cfg.roles == {"da": ["r1", "r2"], "dbb": ["r1", "r2"]}
    assert len(generate_run_specs(cfg)) == 300


def test_single_dashboard_is_half_the_design(db):
    seed("da")
    assert len(generate_run_specs(build_real_matrix(["da"], seed=1, name="p"))) == 150


def test_missing_tasks_personas_or_unconfirmed_fail_loudly(db):
    with pytest.raises(MatrixError, match="no tasks loaded"):
        build_real_matrix(["nothing"], seed=1, name="p")
    seed("da", personas=False)
    with pytest.raises(MatrixError, match="no owner-confirmed low/low persona"):
        build_real_matrix(["da"], seed=1, name="p")


def test_unconfirmed_personas_are_rejected(db):
    seed("da", confirmed=False)
    with pytest.raises(MatrixError, match="persona"):
        build_real_matrix(["da"], seed=1, name="p")


def test_too_few_tasks_per_role_is_reported(db):
    seed("da", n=3)
    with pytest.raises(MatrixError, match="only 3 tasks, expected 5"):
        build_real_matrix(["da"], seed=1, name="p", tasks_per_role=5)
