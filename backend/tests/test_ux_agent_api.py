"""API tests for the T6 UX agent critique endpoint (no real model/network calls)."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.ux_agent.builder import UXAgentError
from app.services.ux_agent.schemas import UXCritiqueResponse

VALID_BODY = {
    "dashboard": "clinic",
    "role": "patient",
    "task_description": "Book an appointment",
    "page_url": "https://example.test/dashboard",
    "visible_text": "Book now",
    "elements": [{"id": "e1", "role": "button", "visible_text": "Book"}],
    "top_k": 3,
}


@pytest.fixture()
def client(db):
    return TestClient(app)


def test_critique_returns_response(client, monkeypatch):
    import app.api.routes.ux_agent as route

    def fake_critique(request, **kwargs):
        return UXCritiqueResponse(findings=[], counts={"retrieval": 0})

    monkeypatch.setattr(route, "critique", fake_critique)
    r = client.post("/ux-agent/critique", json=VALID_BODY)
    assert r.status_code == 200
    assert r.json()["counts"]["retrieval"] == 0


def test_critique_invalid_body_422(client):
    assert client.post("/ux-agent/critique", json={**VALID_BODY, "top_k": 0}).status_code == 422
    assert client.post("/ux-agent/critique", json={"dashboard": "clinic"}).status_code == 422


def test_critique_agent_error_maps_to_502(client, monkeypatch):
    import app.api.routes.ux_agent as route

    def fake_critique(request, **kwargs):
        raise UXAgentError("boom", ["c1"])

    monkeypatch.setattr(route, "critique", fake_critique)
    assert client.post("/ux-agent/critique", json=VALID_BODY).status_code == 502


def test_critique_passes_db_session(client, monkeypatch):
    import app.api.routes.ux_agent as route

    captured = {}

    def fake_critique(request, **kwargs):
        captured.update(kwargs)
        return UXCritiqueResponse(findings=[], counts={"retrieval": 0})

    monkeypatch.setattr(route, "critique", fake_critique)
    assert client.post("/ux-agent/critique", json=VALID_BODY).status_code == 200
    assert captured.get("session") is not None
