"""POST /dashboards/connect: detect the login form on a tiny local site and sign in with a test account."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("playwright")

from app.api.routes import dashboards as route  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402
from app.services.browser import dashboard_adapter as da  # noqa: E402

PAGE = """<html><head><title>Iron Gym Portal</title></head><body>%s</body></html>"""
LOGIN = PAGE % ('<form method="post" action="/login"><input id="email" type="text" placeholder="Email">'
                '<input name="pwd" type="password"><button>Enter</button></form>')


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        body = (LOGIN if self.path in ("/", "/login") else PAGE % "<h1>Welcome member</h1>").encode()
        self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(body)

    def do_POST(self):
        data = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode()
        ok = "pwd=secret" in data
        self.send_response(303); self.send_header("Location", "/home" if ok else "/login"); self.end_headers()


@pytest.fixture()
def site():
    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


@pytest.fixture()
def client(db, tmp_path, monkeypatch):
    cfg = tmp_path / "dashboards.json"
    cfg.write_text(json.dumps({"dashboards": []}), encoding="utf-8")
    monkeypatch.setattr(get_settings(), "dashboards_config", str(cfg))
    da.clear_registry()
    yield TestClient(app)
    da.clear_registry()


def test_connect_detects_login_and_registers(client, site):
    # the real login field has only an id, the password only a name: both must be found without being told
    r = client.post("/dashboards/connect", json={"address": site, "roles": [{"role": "member", "username": "a@b.c", "password": "secret"}]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["name"] == "iron_gym_portal" and body["reset_mode"] == "none"
    assert body["roles"][0]["start_path"] == "/home" and body["roles"][0]["has_login"]
    saved = json.loads(open(get_settings().dashboards_config, encoding="utf-8").read())["dashboards"][0]
    assert saved["no_reset"] is True and "#email" in saved["logins"]["member"]["fields"]
    assert "secret" not in r.text
    # the stored selectors really work in a fresh browser context through the adapter
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        ctx = b.new_context()
        da.get_dashboard("iron_gym_portal").prepare_context(ctx, "member")
        page = ctx.new_page(); page.goto(site + "/home")
        assert "Welcome member" in page.inner_text("body")
        b.close()


def test_connect_reports_wrong_password_and_registers_nothing(client, site):
    r = client.post("/dashboards/connect", json={"address": site, "roles": [{"role": "member", "username": "a", "password": "wrong"}]})
    assert r.status_code == 422 and "rejected" in r.json()["detail"]
    assert json.loads(open(get_settings().dashboards_config, encoding="utf-8").read())["dashboards"] == []


def test_connect_site_down_and_bad_input(client):
    assert client.post("/dashboards/connect", json={"address": "http://127.0.0.1:9", "roles": [{"role": "a"}]}).status_code == 409
    assert client.post("/dashboards/connect", json={"address": "nope", "roles": [{"role": "a"}]}).status_code == 422
    assert client.post("/dashboards/connect", json={"address": "http://x", "roles": [{"role": "a"}, {"role": "a"}]}).status_code == 422


def test_connect_uses_the_friendly_name(client, site):
    r = client.post("/dashboards/connect", json={"address": site, "display_name": "Iron Gym",
                                                 "roles": [{"role": "member", "username": "a@b.c", "password": "secret"}]}).json()
    assert r["name"] == "iron_gym" and r["label"] == "Iron Gym"


def test_outside_sites_need_a_permission_confirmation(client, monkeypatch):
    from app.api.routes import dashboards as r
    monkeypatch.setattr(r, "_is_up", lambda url: False)
    body = {"address": "www.example.com", "roles": [{"role": "ali"}]}
    resp = client.post("/dashboards/connect", json=body)
    assert resp.status_code == 422 and "permission" in resp.json()["detail"]
    resp = client.post("/dashboards/connect", json=dict(body, permission_confirmed=True))
    assert resp.status_code == 409 and "internet" in resp.json()["detail"]      # confirmed, but nothing answers
    assert r._is_local("localhost:2099") and r._is_local("192.168.1.5:80") and not r._is_local("www.example.com")
