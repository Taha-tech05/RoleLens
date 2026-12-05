"""Describe-a-person interview: deterministic levels, constraints, endpoint, and runs with a described persona."""
import pytest
from fastapi.testclient import TestClient

from app.database.connection import session_scope
from app.database.models import Persona, Task
from app.main import app
from app.services import persona_interview as pi
from app.services.experiments.matrix_builder import MatrixError, build_real_matrix
from app.services.experiments.runner import DbPersonaProvider

LOW = dict(age="65plus", reading="struggles", language="second_limited", tech="rarely", icons="no", patience="quit",
           device="phone", vision="larger", motor="sometimes")
HIGH = dict(age="25to44", reading="easy", language="first", tech="daily", icons="yes", patience="persist",
            device="laptop", vision="no", motor="no")


@pytest.mark.parametrize("pts,level", [(0, "low"), (1, "low"), (2, "medium"), (3, "medium"), (4, "high")])
def test_literacy_thresholds(pts, level):
    assert pi.literacy_from_points(pts) == level


@pytest.mark.parametrize("pts,level", [(0, "low"), (2, "low"), (3, "medium"), (4, "medium"), (5, "high"), (6, "high")])
def test_skill_thresholds(pts, level):
    assert pi.skill_from_points(pts) == level


def test_low_and_high_answers_and_constraints():
    spec, why = pi.build_persona("Ali", LOW, "Book a class", dashboard="chem")
    assert (spec.literacy, spec.digital_skill) == ("low", "low") and spec.persona_id == "custom-chem-ali"
    assert set(spec.constraints) >= {"uses a phone with a small screen", "needs larger text", "reads the site in a second language"}
    assert "Book a class" in spec.narrative and "give up quickly" in spec.narrative and "0 of 4" in why["literacy"]
    hi, _ = pi.build_persona("Sam", HIGH)
    assert (hi.literacy, hi.digital_skill, hi.constraints) == ("high", "high", [])


def test_mixed_answers_give_a_combination_the_standard_pair_cannot_express():
    spec, _ = pi.build_persona("Mia", dict(HIGH, reading="struggles", language="second_limited", icons="no", tech="sometimes"))
    assert (spec.literacy, spec.digital_skill) == ("low", "medium")


def test_validation_and_text_cleaning():
    with pytest.raises(pi.InterviewError):
        pi.build_persona("", LOW)
    with pytest.raises(pi.InterviewError):
        pi.build_persona("A", {k: v for k, v in LOW.items() if k != "age"})
    with pytest.raises(pi.InterviewError):
        pi.build_persona("A", dict(LOW, tech="maybe"))
    goal = pi.clean_text("x\x00y\n\n" + "z" * 500)
    assert "\x00" not in goal and "\n" not in goal and len(goal) <= pi.GOAL_MAX


def test_interview_endpoints(db):
    c = TestClient(app)
    qs = c.get("/personas/interview/questions").json()
    assert {q["id"] for q in qs["questions"]} == set(LOW)
    r = c.post("/personas/interview", json={"name": "Ali", "answers": LOW, "goal": "g", "dashboard": "d"})
    assert r.status_code == 200 and r.json()["persona"]["literacy"] == "low" and r.json()["persona"]["confirmed_by_owner"] is False
    assert c.post("/personas/interview", json={"name": "Ali", "answers": {}}).status_code == 422


def _seed(dash="chem", role="ali", confirmed=True):
    spec, _ = pi.build_persona(role, dict(HIGH, reading="struggles", language="second_limited"), dashboard=dash)
    with session_scope() as s:
        s.add(Task(task_id=f"{dash}-1", dashboard=dash, role=role, description="d", expected_outcome_type="judge",
                   expected_outcome_value={"criteria": "x"}, max_steps=35))
        s.add(Persona(persona_id=spec.persona_id, dashboard=dash, role=role, literacy=spec.literacy, digital_skill=spec.digital_skill,
                      constraints=spec.constraints, narrative=spec.narrative, confirmed_by_owner=confirmed))
    return spec


def test_matrix_uses_c1_c2_c3_with_the_described_persona(db):
    spec = _seed()
    cfg = build_real_matrix(["chem"], seed=1, name="x", repetitions=1, custom_persona=True)
    assert [(c.condition, c.level) for c in cfg.configurations] == [("C1", None), ("C2", "custom"), ("C3", "custom")]
    p = DbPersonaProvider().get("chem", "ali", "custom")
    assert (p.literacy, p.digital_skill) == (spec.literacy, spec.digital_skill) and p.persona_id == spec.persona_id


def test_matrix_refuses_unconfirmed_described_persona(db):
    _seed(confirmed=False)
    with pytest.raises(MatrixError):
        build_real_matrix(["chem"], seed=1, name="x", repetitions=1, custom_persona=True)
