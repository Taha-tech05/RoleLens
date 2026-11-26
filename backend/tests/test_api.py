"""API contract tests: tasks, personas, labels, runs/traces/outcomes, experiments, engine preview."""
import pytest
from fastapi.testclient import TestClient

from app.database.connection import session_scope
from app.database.models import Run, TraceStepRow
from app.main import app


@pytest.fixture()
def client(db):
    return TestClient(app)


def test_task_crud_roundtrip_and_validation(client):
    t = {"task_id": "T1", "dashboard": "d", "role": "r", "description": "do it",
         "expected_outcome": {"type": "url", "value": "/x"}, "max_steps": 35}
    assert client.post("/tasks", json=t).status_code == 200
    assert client.get("/tasks/T1").json()["expected_outcome"] == {"type": "url", "value": "/x"}
    assert [x["task_id"] for x in client.get("/tasks?dashboard=d").json()] == ["T1"]
    assert client.get("/tasks/none").status_code == 404
    bad = dict(t, task_id="T2", expected_outcome={"type": "magic", "value": 1})
    assert client.post("/tasks", json=bad).status_code == 422
    assert client.post("/tasks", json=dict(t, task_id="T3", max_steps=99)).status_code == 422   # cap is 35


def test_persona_and_review_label_endpoints(client):
    p = {"role": "patient", "literacy": "low", "digital_skill": "low", "constraints": ["c"], "narrative": "n",
         "confirmed_by_owner": True}
    assert client.post("/personas", json=p).status_code == 200
    assert client.get("/personas").json()[0]["literacy"] == "low"
    lab = {"finding_id": "f1", "reviewer": "hasan", "verdict": "valid", "note": ""}
    assert client.post("/labels", json=lab).status_code == 200
    assert client.get("/labels").json() == [lab]
    assert client.post("/labels", json=dict(lab, verdict="maybe")).status_code == 422            # Hasan's enum


def test_run_trace_outcome_endpoints_and_screenshot_path_safety(client, tmp_artifacts):
    with session_scope() as s:
        s.add(Run(run_id="r1", dashboard="d", role="r", task_id="t", condition="C3", status="completed",
                  outcome={"success": True, "outcome_type": "url"}))
        s.flush()
        s.add(TraceStepRow(run_id="r1", condition="C3", step_number=1, action="click", target_id="e1",
                           screenshot_path="../../etc/passwd"))
    assert client.get("/runs/r1").json()["condition"] == "C3"
    assert client.get("/outcomes/r1").json()["success"] is True
    tr = client.get("/traces/r1").json()
    assert tr[0]["step"] == 1 and tr[0]["action"] == "click" and "screenshot_path" in tr[0]
    assert client.get("/traces/r1/screenshot/1").status_code == 404            # traversal blocked
    assert client.get("/runs/missing").status_code == 404


def test_experiment_status_and_csv_endpoints(client):
    from app.services.experiments import scheduler
    from app.schemas.run import RunMatrixConfig
    cfg = RunMatrixConfig(name="t", seed=1, dashboards=["d"], roles={"d": ["r"]}, tasks={"d/r": ["T1"]}, repetitions=1)
    eid = scheduler.create_experiment(cfg)
    st = client.get(f"/experiments/{eid}").json()
    assert st["seed"] == 1 and st["run_counts"] == {"pending": 5}
    csv = client.get(f"/experiments/{eid}/results.csv").text
    assert csv.startswith("run_id,experiment_id")


@pytest.mark.browser
def test_engine_preview_endpoint_low_vs_high(client):
    from app.services.persona_engine.demo import DEMO_HTML
    r = client.post("/personas/engine-preview", json={"html": DEMO_HTML, "levels": ["low", "high"]}).json()
    assert r["low"]["observation"] != r["high"]["observation"]
    assert client.post("/personas/engine-preview", json={"html": "<p>x</p>", "levels": ["bogus"]}).status_code == 400
