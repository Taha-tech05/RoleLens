"""Dashboard adapter interface (A2). Taha's Dashboard A and Hasan's Dashboard B plug in here.

An adapter knows how to: restore its approved seed snapshot, clear server-side sessions/caches, log a role in,
expose its start URL, report table hashes for the initial-state hash, and expose a read-only DB engine plus
approved verification queries for the outcome checker.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from app.core.config import BACKEND_DIR, get_settings
from app.services.crawler.login import login_with_retry


class DashboardAdapter(ABC):
    name: str
    is_fixture: bool = False         # True => synthetic development fixture, NOT a teammate deliverable
    base_url: str = ""
    snapshot_label: str = ""
    snapshot_source: str | None = None

    def ensure_running(self) -> None:
        """Start the site if this adapter owns its lifecycle (fixtures). External sites are assumed running."""

    def stop(self) -> None: ...

    @abstractmethod
    def restore_snapshot(self) -> None: ...

    def clear_sessions(self) -> None: ...

    def clear_caches(self) -> None: ...

    def prepare_context(self, context, role: str) -> None:
        """Log the role in inside the FRESH browser context (cookies live only in that context)."""

    def initial_url(self, role: str) -> str:
        return self.base_url

    @abstractmethod
    def table_hashes(self) -> dict[str, str]: ...

    def db_engine(self) -> Engine | None:
        return None

    def verification_queries(self) -> dict[str, str]:
        return {}

    def metadata(self) -> dict:
        return {"adapter": type(self).__name__, "is_fixture": self.is_fixture, "snapshot_label": self.snapshot_label,
                "snapshot_source": self.snapshot_source}


class ExternalDashboardAdapter(DashboardAdapter):
    """Adapter for the REAL dashboards (Taha: A, Hasan: B), configured from backend/config/dashboards.json.

    Example entry (Hasan's Dashboard B is a Flask app reset by running seed.py):
      {"name": "dashboard_b", "base_url": "http://127.0.0.1:5002",
       "reset_command": "python seed.py", "reset_cwd": "../dashboards/dashboard_b_course",
       "reset_env": {"COURSEHUB_FLAGS": ""},
       "db_url": "sqlite:///.../coursehub.db", "hash_tables": ["courses", "assignments"],
       "volatile_columns": ["created_at"], "session_tables": ["sessions"],
       "logins": {"student": {"url": "/login", "fields": {"username": "s.ahmed", "password": "password123"},
                              "submit": "button[type=submit]"}},
       "verification_queries": {"submission_exists": "SELECT id FROM submissions WHERE student=:s"}}
    """

    def __init__(self, cfg: dict):
        # Relative paths in the config ("../dashboards/...") are relative to backend/, not to the current directory,
        # so scripts run from the repo root reset and hash the same files as the backend does.
        cfg = dict(cfg)
        if cfg.get("reset_cwd") and not Path(cfg["reset_cwd"]).is_absolute():
            cfg["reset_cwd"] = str((BACKEND_DIR / cfg["reset_cwd"]).resolve())
        db_url = cfg.get("db_url") or ""
        if db_url.startswith("sqlite:///") and db_url[10:] and not Path(db_url[10:]).is_absolute():
            cfg["db_url"] = f"sqlite:///{(BACKEND_DIR / db_url[10:]).resolve()}"
        self.cfg = cfg
        self.name = cfg["name"]
        self.base_url = cfg["base_url"].rstrip("/")
        self.snapshot_label = cfg.get("snapshot_label", "external seed")
        self.snapshot_source = cfg.get("snapshot_source") or cfg.get("reset_command")
        self._engine = create_engine(cfg["db_url"]) if cfg.get("db_url") else None

    def restore_snapshot(self) -> None:
        url = self.cfg.get("reset_url")
        if url:   # HTTP reset (e.g. Dashboard A's POST /api/reset): no local toolchain needed, works across containers
            import httpx
            r = httpx.post(url, timeout=60)
            if r.status_code >= 300:
                raise RuntimeError(f"snapshot restore failed for {self.name}: HTTP {r.status_code} {r.text[-300:]}")
            return
        if self.cfg.get("no_reset"):   # owner chose "no reset": fresh browser per run, site data is not restored (labelled in results)
            return
        cmd = self.cfg.get("reset_command")
        if not cmd:
            raise RuntimeError(f"dashboard {self.name!r} has no reset_command or reset_url configured (needs the real seed script)")
        env = {**os.environ, **{k: str(v) for k, v in self.cfg.get("reset_env", {}).items()}}
        r = subprocess.run(shlex.split(cmd), cwd=self.cfg.get("reset_cwd"), env=env, capture_output=True, text=True,
                           timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"snapshot restore failed for {self.name}: {r.stderr[-500:]}")

    def clear_sessions(self) -> None:
        if not self._engine:
            return
        from sqlalchemy import text
        with self._engine.begin() as c:
            for t in self.cfg.get("session_tables", []):
                c.execute(text(f'DELETE FROM "{t}"'))

    def clear_caches(self) -> None:
        url = self.cfg.get("cache_clear_url")
        if url:
            import httpx
            httpx.post(url, timeout=10)

    def prepare_context(self, context, role: str) -> None:
        login = self.cfg.get("logins", {}).get(role)
        if not login:
            return
        page = context.new_page()

        def submit_form() -> None:
            for sel, val in login["fields"].items():
                page.fill(sel if sel[:1] in "#[.:" else f"[name={sel}]", val)   # CSS selector, or a plain field name
            page.click(login.get("submit", "button[type=submit]"))

        try:
            login_with_retry(page, self.base_url + login["url"], submit_form)
        finally:
            page.close()

    def initial_url(self, role: str) -> str:
        return self.base_url + self.cfg.get("start_paths", {}).get(role, "/")

    def table_hashes(self) -> dict[str, str]:
        from app.services.reset.state_hasher import hash_tables
        engine = self.db_engine()
        if not engine:
            return {}
        return hash_tables(engine, self.cfg.get("hash_tables", []), set(self.cfg.get("volatile_columns", [])))

    def db_engine(self) -> Engine | None:
        if self.cfg.get("state_url"):  # in-memory dashboard: a fresh mirror of its current data on every call
            from app.services.browser.state_mirror import fetch_mirror
            return fetch_mirror(self.base_url + self.cfg["state_url"], self.cfg.get("state_tables", {}))
        return self._engine

    def verification_queries(self) -> dict[str, str]:
        return dict(self.cfg.get("verification_queries", {}))


_REGISTRY: dict[str, DashboardAdapter] = {}


def register_dashboard(adapter: DashboardAdapter) -> None:
    _REGISTRY[adapter.name] = adapter


def get_dashboard(name: str) -> DashboardAdapter:
    if name not in _REGISTRY:
        _load_from_config()
    if name not in _REGISTRY:
        raise KeyError(f"dashboard {name!r} is not registered (real dashboards are pending teammate integration; "
                       f"see docs/integration_guide.md)")
    return _REGISTRY[name]


def _load_from_config() -> None:
    p = Path(get_settings().dashboards_config)
    if p.exists():
        for cfg in json.loads(p.read_text(encoding="utf-8")).get("dashboards", []):
            if cfg["name"] not in _REGISTRY:
                register_dashboard(ExternalDashboardAdapter(cfg))


def clear_registry() -> None:
    _REGISTRY.clear()
