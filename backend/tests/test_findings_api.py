"""Findings API: page-scan findings are stored and listed with their issue_type."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(db):
    return TestClient(app)


def detector_finding(fid="detector-1", **kw):
    return {"finding_id": fid, "source": "detector", "category": "functional", "severity": "medium",
            "page": "http://127.0.0.1:5002/student", "element": "main > p > button", "issue_type": "dead_control",
            "evidence": {"text": "View calendar"}, **kw}


def test_post_then_list_findings(client):
    assert client.post("/findings", json=[detector_finding(), detector_finding("axe-1", source="axe")]).status_code == 200
    rows = client.get("/findings").json()
    assert [r["finding_id"] for r in rows] == ["detector-1", "axe-1"]
    assert rows[0]["issue_type"] == "dead_control" and rows[0]["evidence"]["text"] == "View calendar"
    assert [r["finding_id"] for r in client.get("/findings", params={"source": "axe"}).json()] == ["axe-1"]


def test_reposting_replaces_instead_of_duplicating(client):
    client.post("/findings", json=[detector_finding()])
    client.post("/findings", json=[detector_finding(severity="high")])
    rows = client.get("/findings").json()
    assert len(rows) == 1 and rows[0]["severity"] == "high"


def test_rejects_unknown_source(client):
    assert client.post("/findings", json=[detector_finding(source="guess")]).status_code == 422


def test_deterministic_check_findings_fit_the_shared_schema(client):
    from app.schemas.finding import FindingSchema
    from app.services.deterministic_checks.common import finding
    f = finding(source="detector", category="functional", severity=3, issue_type="dead_control",
                url="http://127.0.0.1:5002/student", element="main > p > button", evidence={"text": "View calendar"})
    assert FindingSchema(**f).severity == "high" and f["run_id"] is None
    assert client.post("/findings", json=[f]).json()[0]["issue_type"] == "dead_control"
