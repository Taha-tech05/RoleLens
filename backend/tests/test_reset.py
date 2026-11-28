"""A2: ten-reset consistency, fresh contexts, session isolation, snapshot restoration.

NOTE: these tests run against the SYNTHETIC FIXTURE dashboard. Real Dashboard A / B are not yet integrated,
so NO claim is made that the real dashboards pass.
"""
import sqlite3

import pytest

from app.services.browser.playwright_manager import PlaywrightManager
from app.services.dashboards.synthetic_clinic import SyntheticClinicAdapter
from app.services.reset.reset_manager import ResetManager
from app.services.reset.state_hasher import hash_tables, normalize_dom

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    adapter = SyntheticClinicAdapter(tmp_path_factory.mktemp("clinic"))
    adapter.ensure_running()
    pw = PlaywrightManager().start()
    yield adapter, pw, ResetManager(pw)
    pw.close()
    adapter.stop()


def test_ten_consecutive_resets_identical_hash_and_fresh_context(env, db):
    adapter, pw, rm = env
    hashes, ctx_ids = [], []
    for _ in range(10):
        r = rm.reset(adapter, role="patient")
        hashes.append(r.initial_state_hash)
        ctx_ids.append(r.metadata["context_id"])
    assert len(set(hashes)) == 1, hashes
    assert len(set(ctx_ids)) == 10                       # a new context every time
    rm.close()


def test_hash_components_recorded(env, db):
    adapter, _, rm = env
    r = rm.reset(adapter)
    assert set(r.table_hashes) == {"patients", "appointments", "notes"} and r.dom_hash
    assert r.metadata["snapshot_id"].startswith("synthetic_clinic:") and r.metadata["is_fixture"] is True


def test_reset_restores_modified_state(env, db):
    adapter, _, rm = env
    before = rm.reset(adapter).initial_state_hash
    con = sqlite3.connect(adapter.live_path)
    con.execute("INSERT INTO appointments(patient_id,date,doctor) VALUES (1,'2031-01-01','Dr. X')")
    con.commit(); con.close()
    modified = hash_tables(adapter.db_engine(), ["appointments"])["appointments"]
    after = rm.reset(adapter)
    assert modified != after.table_hashes["appointments"]        # the modification really was in the DB
    assert after.initial_state_hash == before                    # and reset removed it


def test_browser_state_not_shared_between_resets(env, db):
    adapter, _, rm = env
    r1 = rm.reset(adapter)
    r1.context.add_cookies([{"name": "leak", "value": "1", "url": adapter.base_url}])
    r1.page.evaluate("localStorage.setItem('leak','1')")
    old_ctx = r1.context
    r2 = rm.reset(adapter)
    names = {c["name"] for c in r2.context.cookies()}
    assert "leak" not in names                                # cookie from the previous run is gone
    assert r2.page.evaluate("localStorage.getItem('leak')") is None
    assert r2.context is not old_ctx


def test_sessions_cleared_server_side(env, db):
    adapter, _, rm = env
    rm.reset(adapter)
    rm.reset(adapter)
    con = sqlite3.connect(adapter.live_path)
    # each reset clears all sessions, then the fresh context logs in once -> exactly one session
    assert con.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
    con.close()


def test_reset_records_hash_on_run(env, db):
    from app.database.connection import session_scope
    from app.database.models import Run
    adapter, _, rm = env
    with session_scope() as s:
        s.add(Run(run_id="r1", dashboard="synthetic_clinic", role="patient", task_id="t", condition="C1"))
    res = rm.reset(adapter, run_id="r1")
    with session_scope() as s:
        r = s.get(Run, "r1")
        assert r.initial_state_hash == res.initial_state_hash and r.reset_metadata["dom_hash"] == res.dom_hash


def test_dom_normalisation_ignores_volatile_parts():
    a = '<html><body><input name="csrf_token" value="AAA"><p>Hi   there</p><script nonce="1">x=1</script></body></html>'
    b = '<html><body><input name="csrf_token" value="BBB"><p>Hi there</p><script nonce="2">x=2</script></body></html>'
    assert normalize_dom(a) == normalize_dom(b)
    assert normalize_dom(a) != normalize_dom(a.replace("Hi", "Bye"))


def test_dom_normalisation_ignores_asset_cache_busters_but_keeps_real_params():
    """Found on the real Dashboard A: the Next.js dev server stamps assets with ?v=<timestamp>."""
    from app.services.reset.state_hasher import strip_cache_busters
    a = '<html><head><link href="/_next/static/css/layout.css?v=1795875367872" rel="stylesheet"></head><body><a href="/p?page=2&v=1">x</a></body></html>'
    b = a.replace("1795875367872", "1795875372343").replace("&v=1", "&v=2")
    assert normalize_dom(a) == normalize_dom(b)
    assert normalize_dom(a) != normalize_dom(a.replace("page=2", "page=3"))      # real params still matter
    assert strip_cache_busters("/a.js?v=1&page=2") == "/a.js?page=2" and strip_cache_busters("/a?page=2") == "/a?page=2"
