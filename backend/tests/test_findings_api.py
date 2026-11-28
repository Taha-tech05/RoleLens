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


def test_recommendation_goes_through_the_shared_llm_client(client, monkeypatch):
    import json
    from app.database.connection import session_scope
    from app.database.models import LLMCall
    from app.services.llm.client import LLMClient
    from app.services.llm.providers.mock import MockProvider
    from app.services.recommendation_writer import service
    reply = {"finding_id": "detector-1", "change": "Remove the View calendar button or make it open the calendar",
             "rationale": "Clicking it does nothing, so users think the page is broken."}
    llm = LLMClient(provider=MockProvider(handler=lambda system, messages: json.dumps(reply)))
    monkeypatch.setattr(service, "LLMClient", lambda: llm)
    client.post("/findings", json=[detector_finding()])
    r = client.post("/findings/detector-1/recommendation")
    assert r.status_code == 200 and r.json()["change"].startswith("Remove the View calendar")
    with session_scope() as s:
        assert s.query(LLMCall).filter_by(component="recommendation_writer").count() == 1


def test_recommendation_errors(client):
    assert client.post("/findings/nope/recommendation").status_code == 404
    client.post("/findings", json=[detector_finding()])
    assert client.post("/findings/detector-1/recommendation").status_code == 502  # mock reply is not a recommendation


def test_unknown_run_id_is_rejected(client):
    r = client.post("/findings", json=[detector_finding(run_id="no-such-run")])
    assert r.status_code == 422 and "no-such-run" in r.text


def test_changing_a_verdict_replaces_the_label(client):
    label = {"finding_id": "detector-1", "reviewer": "hasan", "verdict": "valid", "note": ""}
    client.post("/labels", json=label)
    client.post("/labels", json={**label, "verdict": "false_positive"})
    client.post("/labels", json={**label, "reviewer": "ali"})
    rows = client.get("/labels").json()
    assert sorted((r["reviewer"], r["verdict"]) for r in rows) == [("ali", "valid"), ("hasan", "false_positive")]
