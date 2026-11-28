"""Database outcomes for in-memory dashboards, derived severity, and issue-type preservation."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.schemas.finding import FindingSchema
from app.services.browser.dashboard_adapter import ExternalDashboardAdapter
from app.services.browser.state_mirror import build_mirror
from app.services.outcome_checker.database_checker import check_database
from app.services.report_diff.diff import diff_runs
from app.services.synthesis.adapters import from_schema, synthesize_schemas
from app.services.tasks.validation import validate_task

REPO = Path(__file__).resolve().parents[2]


def _config():
    data = json.loads((REPO / "backend/config/dashboards.example.json").read_text(encoding="utf-8"))
    return next(d for d in data["dashboards"] if d["name"] == "dashboard_a")


def _booking_task():
    tasks = json.loads((REPO / "data/planted_issues/dashboard_a/tasks.json").read_text(encoding="utf-8"))
    raw = next(t for t in tasks if t["task_id"] == "DA-PAT-04")
    return validate_task({**raw, "dashboard": "dashboard_a"})


def _appointment(**overrides):
    return {"id": "a1", "patient_id": "pat-001", "doctor_id": "doc-002", "date": "2030-01-15", "time": "10:00",
            "reason": "x", "status": "completed", **overrides}


@pytest.fixture()
def state_server():
    state = {"appointments": [_appointment()], "records": []}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200 if self.path == "/api/state" else 404)
            self.end_headers()
            self.wfile.write(json.dumps(state).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield state, f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def test_booking_outcome_follows_live_dashboard_state(state_server):
    state, url = state_server
    adapter = ExternalDashboardAdapter({**_config(), "base_url": url})
    value = _booking_task().expected_outcome.value
    check = lambda: check_database(adapter.db_engine(), adapter.verification_queries(), value)  # noqa: E731

    seed_hashes = adapter.table_hashes()
    assert set(seed_hashes) == {"appointments", "records"}
    assert check().success is False

    state["appointments"].append(_appointment(id="a2", status="scheduled"))
    assert check().success is True
    assert adapter.table_hashes() != seed_hashes

    state["appointments"].pop()
    assert check().success is False
    assert adapter.table_hashes() == seed_hashes


def test_unreachable_state_export_raises_instead_of_failing_the_task(state_server):
    _, url = state_server
    adapter = ExternalDashboardAdapter({**_config(), "base_url": url, "state_url": "/missing"})
    with pytest.raises(RuntimeError, match="could not read dashboard state"):
        adapter.db_engine()


@pytest.mark.parametrize("state, tables", [
    ({}, {"appointments": ["id"]}),
    ({"appointments": [{"id": 1}]}, {"appointments": ["id", "status"]}),
    ({"x": []}, {'x"; drop': ["id"]}),
])
def test_mirror_rejects_bad_export_or_schema(state, tables):
    with pytest.raises(ValueError):
        build_mirror(state, tables)


def _finding(finding_id, run_id="r1", **fields):
    base = dict(source="agent", category="usability", role="patient", task_id="t", page="/p", element="button:x")
    return FindingSchema(finding_id=finding_id, run_id=run_id, **{**base, **fields})


@pytest.mark.parametrize("issue_type, runs, expected", [
    ("confusion", 1, "low"), ("confusion", 3, "medium"), ("failed", 1, "medium"), ("failed", 3, "medium"),
    ("abandon", 1, "medium"), ("abandon", 2, "high"),
])
def test_agent_findings_get_severity_from_evidence_and_run_count(issue_type, runs, expected):
    findings = [_finding(f"f{i}", f"r{i}", evidence={"issue_type": issue_type, "description": "d"},
                         fingerprint="same") for i in range(runs)]
    result = synthesize_schemas(findings)
    assert [f.severity for f in result.findings] == [expected]
    assert result.counts["by_severity"][expected] == 1 and "" not in result.counts["by_severity"]


def test_supplied_severity_is_kept_and_results_are_ranked():
    result = synthesize_schemas([
        _finding("low", element="a", issue_type="confusion"),
        _finding("given", element="b", severity="critical", source="axe"),
        _finding("mid", element="c", issue_type="failed"),
    ])
    assert [f.finding_id for f in result.findings] == ["given", "mid", "low"]
    assert result.findings[0].severity == "critical"


def test_different_issue_types_on_one_element_stay_separate():
    result = synthesize_schemas([_finding("a", issue_type="ambiguous_label"),
                                 _finding("b", issue_type="missing_feedback")])
    assert sorted(f.issue_type for f in result.findings) == ["ambiguous_label", "missing_feedback"]


def test_untyped_findings_merge_only_when_the_evidence_matches():
    different = synthesize_schemas([_finding("a", source="ux_agent", evidence="label is ambiguous"),
                                    _finding("b", source="ux_agent", evidence="no feedback after click")])
    assert len(different.findings) == 2
    repeated = synthesize_schemas([
        _finding("a", "r1", source="ux_agent", evidence={"description": "Label is ambiguous", "shot": "1.png"}),
        _finding("b", "r2", source="ux_agent", evidence={"description": "label is  ambiguous", "shot": "2.png"}),
    ])
    assert len(repeated.findings) == 1


def test_run_diff_separates_untyped_findings_without_fingerprints():
    before = [from_schema(_finding("a", source="ux_agent", evidence="label is ambiguous"))]
    after = [from_schema(_finding("b", "r2", source="ux_agent", evidence="no feedback after click"))]
    assert diff_runs(before, after).counts == {"resolved": 1, "still_present": 0, "new": 1, "total": 2}
