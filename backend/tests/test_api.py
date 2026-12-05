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


def test_launch_validates_input_and_creates_the_experiment(client, monkeypatch):
    """B2: an experiment can be launched from the UI. The background thread is stubbed so no browser or model is used."""
    from app.api.routes import experiments as exp_routes
    from app.api.routes.tasks import upsert_task
    from app.database.models import Persona as PersonaRow
    from app.schemas.task import ExpectedOutcome, Task
    started = []
    monkeypatch.setattr(exp_routes, "_start_background", lambda eid, allow_unfrozen, config_version: started.append((eid, allow_unfrozen, config_version)) or True)
    body = {"dashboards": ["dx"], "name": "ui-pilot", "repetitions": 1, "pilot_limit": 4}
    assert client.post("/experiments/launch", json=body).status_code == 400                 # no tasks loaded yet
    with session_scope() as s:
        for role in ("r1", "r2"):
            for i in range(5):
                upsert_task(s, Task(task_id=f"dx-{role}-{i}", dashboard="dx", role=role, description="d", expected_outcome=ExpectedOutcome(type="url", value="/x")))
            for lvl in ("low", "high"):
                s.merge(PersonaRow(persona_id=f"dx-{role}-{lvl}", dashboard="dx", role=role, literacy=lvl, digital_skill=lvl, constraints=[], narrative="n", confirmed_by_owner=True))
    opts = client.get("/experiments/options").json()
    assert opts["dashboards"]["dx"]["roles"] == {"r1": 5, "r2": 5} and opts["dashboards"]["dx"]["personas"] == 4
    r = client.post("/experiments/launch", json=body).json()
    assert r["planned_runs"] == 4 and r["started"] is True and len(started) == 1
    st = client.get(f"/experiments/{r['experiment_id']}").json()
    assert st["run_counts"] == {"pending": 4}
    assert client.post("/experiments/launch", json={**body, "name": "bad name!"}).status_code == 422          # name pattern
    assert client.post("/experiments/launch", json={**body, "pilot_limit": None}).status_code in (200, 400)   # full design needs a frozen config


def test_runs_and_findings_can_be_filtered_by_dashboard(client):
    from app.database.models import Finding
    with session_scope() as s:
        for rid, dash in (("ra", "site_a"), ("rb", "site_b")):
            s.add(Run(run_id=rid, dashboard=dash, role="r", task_id="t", condition="C3", status="completed"))
        s.flush()
        for fid, rid in (("fa", "ra"), ("fb", "rb")):
            s.add(Finding(finding_id=fid, run_id=rid, source="agent", category="usability", evidence={}))
    assert [r["run_id"] for r in client.get("/runs?dashboard=site_b").json()] == ["rb"]
    assert [f["finding_id"] for f in client.get("/findings?dashboard=site_a").json()] == ["fa"]


def test_latest_batch_only(client):
    from datetime import datetime, timedelta, timezone
    from app.database.models import Experiment
    t0 = datetime.now(timezone.utc)
    with session_scope() as s:
        for eid, age in (("old", 5), ("new", 0)):
            s.add(Experiment(experiment_id=eid, name=eid, seed=1, config={}, created_at=t0 - timedelta(hours=age)))
        s.flush()
        for rid, eid in (("r_old", "old"), ("r_new", "new")):
            s.add(Run(run_id=rid, experiment_id=eid, dashboard="site_x", role="r", task_id="t", condition="C3", status="completed"))
    assert [r["run_id"] for r in client.get("/runs?dashboard=site_x&latest=true").json()] == ["r_new"]
    assert len(client.get("/runs?dashboard=site_x").json()) == 2


def test_ttl_cache_reuses_results_per_database():
    from app.core.ttl_cache import clear_cache, ttl_cached
    clear_cache()
    calls = []

    @ttl_cached(60)
    def slow(x):
        calls.append(x)
        return x * 2
    assert slow(2) == 4 and slow(2) == 4 and calls == [2]
    assert slow(3) == 6 and calls == [2, 3]
    clear_cache()
    slow(2)
    assert calls == [2, 3, 2]
