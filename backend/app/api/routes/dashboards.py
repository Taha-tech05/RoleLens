"""Dashboard registry for the Setup page: list registered sites (with a live health ping), register a new one,
and dry-run a task's expected outcome against the live site before any tokens are spent.

Safety: a site registered through the API can only be reset through an HTTP ``reset_url`` (never a shell command, which
would be remote code execution), and passwords are written to the local, gitignored ``dashboards.json`` only. They are
never returned by any endpoint. Only owned or staging sites with test accounts and synthetic data belong here.
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.schemas.task import ExpectedOutcome, Task
from app.services.browser.dashboard_adapter import ExternalDashboardAdapter, get_dashboard, register_dashboard

router = APIRouter(prefix="/dashboards", tags=["dashboards"])

_NAME = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
_LEVEL_CHOICES = ("low", "medium", "high")


class RoleLogin(BaseModel):
    role: str = Field(min_length=1, max_length=40)
    username: str = ""
    password: str = ""
    login_url: str = "/login"
    username_field: str = "username"
    password_field: str = "password"
    start_path: str = "/"


class NewDashboard(BaseModel):
    name: str
    base_url: str
    reset_url: str | None = None
    roles: list[RoleLogin] = Field(min_length=1)


class OutcomeProbe(BaseModel):
    role: str
    expected_outcome: ExpectedOutcome
    description: str = "outcome probe"


def _config_path() -> Path:
    return Path(get_settings().dashboards_config)


def _read_config() -> dict:
    p = _config_path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"dashboards": []}


def _write_config(cfg: dict) -> None:
    p = _config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def _is_up(url: str) -> bool:
    try:
        return httpx.get(url, timeout=1.5, follow_redirects=True).status_code < 500
    except Exception:
        return False


def _public(cfg: dict, up: bool) -> dict:
    """Never include passwords or commands."""
    logins = cfg.get("logins", {})
    roles = sorted(set(logins) | set(cfg.get("start_paths", {})))
    return {
        "name": cfg["name"], "base_url": cfg["base_url"], "up": up,
        "snapshot_label": cfg.get("snapshot_label", ""),
        "can_reset": bool(cfg.get("reset_url") or cfg.get("reset_command")),
        "verification_queries": sorted(cfg.get("verification_queries", {})),
        "roles": [{"role": r, "has_login": r in logins,
                   "username": next(iter(logins[r]["fields"].values()), "") if r in logins else "",
                   "start_path": cfg.get("start_paths", {}).get(r, "/")} for r in roles],
    }


def _validate_url(url: str, what: str) -> str:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.netloc:
        raise HTTPException(422, f"{what} must be an http(s) URL, e.g. http://127.0.0.1:5002")
    return url.rstrip("/")


@router.get("")
def list_dashboards():
    cfgs = _read_config().get("dashboards", [])
    with ThreadPoolExecutor(max_workers=max(1, len(cfgs))) as pool:
        ups = list(pool.map(lambda c: _is_up(c["base_url"]), cfgs))
    return [_public(c, u) for c, u in zip(cfgs, ups)]


@router.post("")
def register(body: NewDashboard):
    if not _NAME.match(body.name):
        raise HTTPException(422, "name must be lowercase letters, digits or _, starting with a letter (2-41 chars)")
    base = _validate_url(body.base_url, "base_url")
    reset = _validate_url(body.reset_url, "reset_url") if body.reset_url else None
    roles = [r.role.strip() for r in body.roles]
    if len(set(roles)) != len(roles) or not all(roles):
        raise HTTPException(422, "each role needs a unique, non-empty name")
    cfg = _read_config()
    if any(d["name"] == body.name for d in cfg["dashboards"]):
        raise HTTPException(409, f"a dashboard named {body.name!r} is already registered")
    entry: dict = {"name": body.name, "base_url": base, "snapshot_label": "registered from the Setup page",
                   "logins": {}, "start_paths": {}}
    if reset:
        entry["reset_url"] = reset
    for r in body.roles:
        if r.username and r.password:
            entry["logins"][r.role.strip()] = {
                "url": r.login_url, "submit": "button[type=submit]",
                "fields": {r.username_field: r.username, r.password_field: r.password}}
        entry["start_paths"][r.role.strip()] = r.start_path or "/"
    cfg["dashboards"].append(entry)
    _write_config(cfg)
    register_dashboard(ExternalDashboardAdapter(entry))
    return _public(entry, _is_up(base))


class DashboardPatch(BaseModel):
    base_url: str | None = None
    reset_url: str | None = None


@router.patch("/{name}")
def update_dashboard(name: str, body: DashboardPatch):
    """Fix a registered site's address or add its HTTP reset URL (needed before runs can start from a clean state)."""
    cfg = _read_config()
    entry = next((d for d in cfg["dashboards"] if d["name"] == name), None)
    if entry is None:
        raise HTTPException(404, f"dashboard {name!r} is not registered")
    if body.base_url:
        entry["base_url"] = _validate_url(body.base_url, "base_url")
    if body.reset_url:
        entry["reset_url"] = _validate_url(body.reset_url, "reset_url")
    _write_config(cfg)
    register_dashboard(ExternalDashboardAdapter(entry))
    return _public(entry, _is_up(entry["base_url"]))


@router.post("/{name}/check-outcome")
def check_outcome(name: str, probe: OutcomeProbe):
    """Dry run: open the site as ``role`` at its start page (no agent, no LLM, read-only) and evaluate the expected
    outcome. A sound outcome should be NOT satisfied at the start; if it already is, every agent would 'succeed'."""
    try:
        adapter = get_dashboard(name)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    eo = probe.expected_outcome
    if eo.type == "judge":
        return {"ok": True, "status": "judge", "message": "Judge-based outcomes are decided by a model after the run; "
                "there is nothing to dry-run."}
    if eo.type == "db":
        qid = eo.value.get("query_id") if isinstance(eo.value, dict) else None
        known = sorted(adapter.verification_queries())
        if qid not in known:
            return {"ok": False, "status": "unknown_query",
                    "message": f"query_id {qid!r} is not defined for {name}. Available: {', '.join(known) or 'none'}"}
    if not _is_up(adapter.base_url):
        return {"ok": False, "status": "site_down", "message": f"{adapter.base_url} is not reachable. Start it first."}
    from playwright.sync_api import sync_playwright

    from app.services.outcome_checker.checker import OutcomeChecker
    task = Task(task_id="probe", dashboard=name, role=probe.role, description=probe.description,
                expected_outcome=eo, max_steps=5)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                ctx = browser.new_context()
                adapter.prepare_context(ctx, probe.role)
                page = ctx.new_page()
                page.goto(adapter.initial_url(probe.role), wait_until="domcontentloaded", timeout=20000)
                result = OutcomeChecker().check(task, page, adapter=adapter)
                start_url = page.url
            finally:
                browser.close()
    except Exception as exc:  # browser/login problems are reported, not 500s
        return {"ok": False, "status": "error", "message": f"could not open the site as {probe.role}: {type(exc).__name__}: {exc}"[:400]}
    if result.success:
        return {"ok": False, "status": "already_satisfied", "start_url": start_url,
                "message": "This outcome is already true at the start page, so every run would count as a success. "
                           "Make it more specific (a state the agent has to reach)."}
    return {"ok": True, "status": "not_yet_satisfied", "start_url": start_url,
            "message": "Valid: the outcome is not true at the start page, so the agent has to reach it.",
            "detail": result.reason}
