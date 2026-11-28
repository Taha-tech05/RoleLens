"""Browser tests for crawler/adapter login and sign-out handling.

The local site mimics what broke on Dashboard A: the login form is visible before its submit handler is attached
(so an early click sends the form natively), pages need a session cookie, and sign-out is a button on every page.
"""
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

import pytest

from app.services.browser.dashboard_adapter import ExternalDashboardAdapter
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.crawler import crawler as crawler_module
from app.services.crawler import login as login_module
from app.services.crawler.crawler import CrawlConfig, crawl
from app.services.crawler.login import LoginError

HYDRATION_DELAY_S = 0.8
PASSWORD = "secret-pass"

LOGIN_PAGE = """<form><input name="email" type="email"><input name="password" type="password">
<button type="submit">Sign in</button></form>
<script>addEventListener('load', () => {
  const s = document.createElement('script'); s.src = '/hydrate.js'; document.body.appendChild(s); });</script>"""

HYDRATE_JS = """document.querySelector('form').addEventListener('submit', async e => {
  e.preventDefault();
  const r = await fetch('/session', {method: 'POST', body: document.querySelector('[name=password]').value});
  if (r.ok) location.href = '/home';
});"""

NAV = """<nav><a href="/home">Home</a> <a href="/records">Records</a> <a href="/book">Book</a></nav>"""
BUTTON_LOGOUT = """<button type="button" onclick="fetch('/logout',{method:'POST'}).then(() =>
  setTimeout(() => location.href='/login', 300))">Sign out</button>"""
LINK_LOGOUT = """<a href="/signout">Log out</a>"""

PROTECTED = {"/home": "Welcome", "/records": "Your records", "/book": "Booking form"}


class Site:
    logout_html = BUTTON_LOGOUT


def _handler(site):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body="", headers=(), content_type="text/html"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            for key, value in headers:
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(body.encode())

        def do_GET(self):
            path = urlsplit(self.path).path
            logged_in = "session=ok" in (self.headers.get("Cookie") or "")
            if path == "/login":
                self._send(200, LOGIN_PAGE)
            elif path == "/hydrate.js":
                time.sleep(HYDRATION_DELAY_S)
                self._send(200, HYDRATE_JS, content_type="application/javascript")
            elif path == "/signout":
                self._send(302, headers=[("Location", "/login"), ("Set-Cookie", "session=; Max-Age=0; Path=/")])
            elif path in PROTECTED:
                if not logged_in:
                    self._send(302, headers=[("Location", "/login")])
                else:
                    self._send(200, f"{NAV}<main><h1>{PROTECTED[path]}</h1></main>{site.logout_html}")
            else:
                self._send(404, "missing")

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            if self.path == "/session" and body == PASSWORD:
                self._send(200, headers=[("Set-Cookie", "session=ok; Path=/")])
            elif self.path == "/logout":
                self._send(200, headers=[("Set-Cookie", "session=; Max-Age=0; Path=/")])
            else:
                self._send(401)

    return Handler


@pytest.fixture()
def site():
    state = Site()
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(state))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{server.server_address[1]}"
    yield state
    server.shutdown()
    server.server_close()


def _config(site, tmp_path, password=PASSWORD):
    return CrawlConfig(base_url=site.url, role="patient", login_email="a@example.com", login_password=password,
                       output_dir=str(tmp_path))


def _adapter(site, password=PASSWORD):
    return ExternalDashboardAdapter({
        "name": "local", "base_url": site.url,
        "logins": {"patient": {"url": "/login", "fields": {"email": "a@example.com", "password": password}}},
    })


@pytest.fixture()
def short_timeout(monkeypatch):
    """Keep the wrong-password tests fast."""
    real = login_module.login_with_retry

    def quick(page, url, submit, **kwargs):
        return real(page, url, submit, result_timeout=1500)

    monkeypatch.setattr(crawler_module, "login_with_retry", quick)
    monkeypatch.setattr("app.services.browser.dashboard_adapter.login_with_retry", quick)


@pytest.mark.parametrize("label", ["Sign out", "Log out", "Logout", "sign-off", "/api/auth/logout", "/signout"])
def test_logout_pattern_matches(label):
    assert crawler_module._LOGOUT_RE.search(label)


@pytest.mark.parametrize("label", ["Sign in", "Log in", "Catalog outline", "Log outcome", "Sign up", "/blog/outreach"])
def test_logout_pattern_ignores_other_controls(label):
    assert not crawler_module._LOGOUT_RE.search(label)


@pytest.mark.browser
def test_adapter_logs_in_when_form_handler_attaches_late(site):
    with PlaywrightManager(headless=True) as manager:
        context = manager.new_context()
        _adapter(site).prepare_context(context, "patient")
        page = context.new_page()
        page.goto(site.url + "/records")
        assert urlsplit(page.url).path == "/records"
        context.close()


@pytest.mark.browser
def test_adapter_raises_on_failed_login_without_leaking_password(site, short_timeout):
    with PlaywrightManager(headless=True) as manager:
        context = manager.new_context()
        with pytest.raises(LoginError) as error:
            _adapter(site, password="wrong-value").prepare_context(context, "patient")
        assert "wrong-value" not in str(error.value)
        context.close()


@pytest.mark.browser
@pytest.mark.parametrize("logout_html", [BUTTON_LOGOUT, LINK_LOGOUT], ids=["button", "link"])
def test_crawl_keeps_session_and_records_logout_last(site, tmp_path, logout_html):
    site.logout_html = logout_html
    graph = crawl(_config(site, tmp_path))

    nodes = {urlsplit(node.url).path: node for node in graph.nodes}
    assert set(nodes) == {"/home", "/records", "/book", "/login"}
    for path, heading in PROTECTED.items():  # every protected page was captured while logged in
        html = open(nodes[path].dom_path, encoding="utf-8").read()
        assert heading in html and 'type="password"' not in html

    by_id = {node.node_id: urlsplit(node.url).path for node in graph.nodes}
    edges = [(by_id[e.source_id], by_id[e.target_id], e.label) for e in graph.edges]
    assert not [e for e in edges if e[2] == "Sign in"]
    logout_edges = {(source, target) for source, target, label in edges if label in ("Sign out", "Log out")}
    assert logout_edges == {(path, "/login") for path in PROTECTED}
    assert not [e for e in edges if e[0] == "/login"]  # the signed-out page is not expanded


@pytest.mark.browser
def test_crawl_fails_loudly_on_bad_credentials(site, tmp_path, short_timeout):
    with pytest.raises(LoginError):
        crawl(_config(site, tmp_path, password="wrong-value"))
    assert not (tmp_path / "graph.json").exists()


@pytest.mark.browser
def test_cli_exits_non_zero_when_login_fails(site, tmp_path, short_timeout, capsys):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app" / "services"))
    from crawler import cli
    from crawler import crawler as standalone_crawler

    real = standalone_crawler.login_with_retry
    standalone_crawler.login_with_retry = lambda page, url, submit: real(page, url, submit, result_timeout=1500)
    try:
        code = cli.main(["--base-url", site.url, "--role", "patient", "--email", "a@example.com",
                         "--password", "wrong-value", "--output-dir", str(tmp_path)])
    finally:
        standalone_crawler.login_with_retry = real
    captured = capsys.readouterr()
    assert code == 1
    assert "login failed" in captured.err and "wrong-value" not in captured.err
