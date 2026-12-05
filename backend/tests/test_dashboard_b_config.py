"""Dashboard B's config entry: reset is repeatable and every task's outcome query is valid and checkable."""
import json
import sqlite3
from pathlib import Path

from app.services.browser.dashboard_adapter import ExternalDashboardAdapter
from app.services.outcome_checker.database_checker import check_database, validate_readonly_sql
from app.services.tasks.validation import validate_task

ROOT = Path(__file__).resolve().parents[2]
DASH = ROOT / "dashboards" / "dashboard_b_course"


def adapter(tmp_path):
    cfg = next(d for d in json.loads((ROOT / "backend/config/dashboards.example.json").read_text())["dashboards"]
               if d["name"] == "dashboard_b")
    db = tmp_path / "coursehub.db"  # never touch the dev database
    return ExternalDashboardAdapter({**cfg, "reset_cwd": str(DASH), "reset_env": {"COURSEHUB_DB": str(db)},
                                     "db_url": f"sqlite:///{db}"}), db


def test_reset_is_repeatable_while_the_engine_is_open(tmp_path):
    a, _ = adapter(tmp_path)
    a.restore_snapshot()
    first = a.table_hashes()
    a.restore_snapshot()  # the engine still holds a pooled connection to the file here
    assert first and a.table_hashes() == first


def test_every_db_task_fails_on_the_seed_and_passes_once_done(tmp_path):
    a, db = adapter(tmp_path)
    a.restore_snapshot()
    queries = a.verification_queries()
    tasks = [validate_task(t) for t in json.loads((DASH / "tasks.json").read_text())]
    db_tasks = [t for t in tasks if t.expected_outcome.type == "db"]
    assert len(tasks) == 10 and len(db_tasks) == 6
    for q in queries.values():
        validate_readonly_sql(q)
    for t in db_tasks:
        assert not check_database(a.db_engine(), queries, t.expected_outcome.value).success, t.task_id
    con = sqlite3.connect(db)  # what a successful agent would leave behind
    with con:
        con.execute("INSERT INTO submissions VALUES (9, 2, 3, 'answer', '2026-12-01 10:00', NULL, NULL)")
        con.execute("INSERT INTO enrollments VALUES (3, 4)")
        con.execute("UPDATE submissions SET grade = 75 WHERE id = 3")
        con.execute("INSERT INTO announcements VALUES (9, 2, 'Exam', 'Hall B', '2026-12-01 10:00')")
        con.execute("UPDATE assignments SET due_date = '2026-12-15' WHERE id = 1")
        con.execute("INSERT INTO assignments VALUES (9, 2, 'New', 'x', '2026-12-20')")
    con.close()
    for t in db_tasks:
        assert check_database(a.db_engine(), queries, t.expected_outcome.value).success, t.task_id


def test_relative_paths_resolve_from_backend_not_the_current_directory(tmp_path, monkeypatch):
    cfg = next(d for d in json.loads((ROOT / "backend/config/dashboards.example.json").read_text())["dashboards"]
               if d["name"] == "dashboard_b")
    monkeypatch.chdir(tmp_path)  # e.g. a script started from the repo root
    a = ExternalDashboardAdapter(cfg)
    assert Path(a.cfg["reset_cwd"]) == DASH
    assert Path(a.db_engine().url.database) == DASH / "coursehub.db"


def test_http_reset_url_is_used_instead_of_a_local_command(monkeypatch):
    """Containers reset Dashboard A through POST /api/reset (no Node toolchain in the backend image)."""
    from app.services.browser.dashboard_adapter import ExternalDashboardAdapter
    calls = []

    class R:
        status_code = 200
        text = "ok"

    import httpx
    monkeypatch.setattr(httpx, "post", lambda url, timeout=0: calls.append(url) or R())
    ExternalDashboardAdapter({"name": "x", "base_url": "http://x", "reset_url": "http://x/api/reset"}).restore_snapshot()
    assert calls == ["http://x/api/reset"]
    R.status_code = 500
    import pytest
    with pytest.raises(RuntimeError, match="HTTP 500"):
        ExternalDashboardAdapter({"name": "x", "base_url": "http://x", "reset_url": "http://x/api/reset"}).restore_snapshot()
