"""T3: semantic outcome validation, legacy normalization, and real T2 task-file loading."""
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.task import Task
from app.services.tasks.validation import (
    normalize_expected_outcome,
    validate_outcome,
    validate_task,
)

ROOT = Path(__file__).resolve().parents[2]
TASKS_FILE = ROOT / "data" / "planted_issues" / "dashboard_a" / "tasks.json"


def make_task(task_id="V1", outcome_type="url", value="/x", **extra):
    return {"task_id": task_id, "dashboard": "dashboard_a", "role": "patient", "description": "do it",
            "expected_outcome": {"type": outcome_type, "value": value}, **extra}


@pytest.mark.parametrize("value", ["/records", "https://clinic.example/records",
                                   {"url": "/records", "match": "path"}, {"url": "/r.*"},
                                   {"url": "/r.*", "match": "regex"}])
def test_valid_url_outcomes(value):
    assert validate_outcome("url", value)["type"] == "url"


@pytest.mark.parametrize("value", ["", "   ", 42, {}, {"url": ""}, {"url": "/x", "match": "nope"},
                                   {"url": "[", "match": "regex"}])
def test_invalid_url_outcomes(value):
    with pytest.raises(ValueError):
        validate_outcome("url", value)


@pytest.mark.parametrize("value", ["Appointment booked", {"text": "pending"},
                                   {"text": "p.*", "regex": True, "case_sensitive": True}])
def test_valid_text_outcomes(value):
    assert validate_outcome("text", value)["type"] == "text"


@pytest.mark.parametrize("value", ["", None, 7, {}, {"text": "  "}, {"text": "x", "regex": "yes"},
                                   {"text": "[", "regex": True}])
def test_invalid_text_outcomes(value):
    with pytest.raises(ValueError):
        validate_outcome("text", value)


@pytest.mark.parametrize("value,expected", [
    ({"query_id": "appointment_exists", "params": {"date": "2026-12-01", "count": 3, "ok": True}},
     {"query_id": "appointment_exists", "params": {"date": "2026-12-01", "count": 3, "ok": True}}),
    ("appointments:patient_id=pat-001,doctor_id=doc-002,count=3,active=true,weight=1.5",
     {"query_id": "appointments",
      "params": {"patient_id": "pat-001", "doctor_id": "doc-002", "count": 3, "active": True, "weight": 1.5}}),
    ("records:patient_id=pat-001,count=0,flag=false",
     {"query_id": "records", "params": {"patient_id": "pat-001", "count": 0, "flag": False}}),
])
def test_valid_db_outcomes(value, expected):
    assert validate_outcome("db", value) == {"type": "db", "value": expected}


@pytest.mark.parametrize("value", ["", "appointments", "appointments:badpair", ":patient_id=pat-001",
                                   {"query_id": "", "params": {}}, {"params": {}},
                                   {"query_id": "q", "params": []},
                                   {"query_id": "q", "params": {"ids": [1, 2]}}])
def test_invalid_db_outcomes(value):
    with pytest.raises(ValueError):
        validate_outcome("db", value)


def test_valid_and_invalid_judge_outcomes():
    assert validate_outcome("judge", {"criteria": "The confirmation is clear"}) == {
        "type": "judge", "value": {"criteria": "The confirmation is clear"}}
    for value in ("clear", {}, {"criteria": ""}, None):
        with pytest.raises(ValueError):
            validate_outcome("judge", value)


def test_unknown_type_and_bad_task_fields():
    with pytest.raises(ValueError, match="unsupported outcome type"):
        normalize_expected_outcome({"type": "magic", "value": 1})
    with pytest.raises(ValueError):
        validate_task(make_task(outcome_type="db", value="appointments:bad"))
    with pytest.raises(ValueError):
        validate_task(make_task(max_steps=99))
    assert isinstance(validate_task(make_task(value="appointments:patient_id=pat-001")), Task)


def test_invalid_outcome_returns_422(db):
    client = TestClient(app)
    payload = make_task(task_id="V-BAD", outcome_type="db", value="appointments:bad")
    assert client.post("/tasks", json=payload).status_code == 422
    assert client.post("/tasks", json=make_task(task_id="V-OK", outcome_type="db",
                                                 value="appointments:patient_id=pat-001")).status_code == 200


def test_dry_run_loads_real_t2_task_file():
    scripts_dir = ROOT / "scripts"
    if str(scripts_dir) not in sys.path:
        sys.path.insert(0, str(scripts_dir))
    from load_tasks import load_tasks

    tasks = load_tasks(TASKS_FILE, dry_run=True)
    assert len(tasks) == 10
    assert {t.dashboard for t in tasks} == {"dashboard_a"}
    assert all(t.max_steps == 35 for t in tasks)
    booked = next(t for t in tasks if t.task_id == "DA-PAT-04")
    assert booked.expected_outcome.value == {"query_id": "appointments", "params": {
        "patient_id": "pat-001", "doctor_id": "doc-002", "status": "scheduled"}}
    records = next(t for t in tasks if t.task_id == "DA-DOC-03")
    assert records.expected_outcome.value == {"query_id": "records",
                                              "params": {"patient_id": "pat-001", "count": 3}}
