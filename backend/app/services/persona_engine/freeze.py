"""Parameter freeze + versioning (7.11).

freeze_config() writes <dir>/<version>.frozen.json (config, sha256, git commit, timestamp) and a DB row.
A frozen version can never be overwritten. A genuine bug fix needs a NEW version
(new_version_from) so historical experiment settings stay intact.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import REPO_DIR, get_settings
from app.database.connection import session_scope
from app.database.models import PersonaEngineConfigRow
from app.services.persona_engine.config import PersonaEngineConfig, default_config


class ConfigAlreadyFrozen(RuntimeError):
    pass


class ConfigTampered(RuntimeError):
    pass


class ConfigNotFrozen(RuntimeError):
    pass


def git_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_DIR, capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "unavailable (not a git repository)"
    except Exception:
        return "unavailable (git not found)"


def _dir(config_dir: str | Path | None) -> Path:
    d = Path(config_dir or get_settings().persona_engine_config_dir)
    d.mkdir(parents=True, exist_ok=True)
    return d


def frozen_path(version: str, config_dir=None) -> Path:
    return _dir(config_dir) / f"{version}.frozen.json"


def freeze_config(cfg: PersonaEngineConfig, *, config_dir=None, note: str = "", commit: str | None = None,
                  record_in_db: bool = True) -> dict:
    p = frozen_path(cfg.version, config_dir)
    if p.exists():
        raise ConfigAlreadyFrozen(f"version {cfg.version!r} is already frozen; create a new version instead")
    rec = {"version": cfg.version, "config": cfg.model_dump(), "config_sha256": cfg.sha256(),
           "git_commit": commit or git_commit(), "frozen_at": datetime.now(timezone.utc).isoformat(), "note": note}
    p.write_text(json.dumps(rec, indent=2, sort_keys=True), encoding="utf-8")
    if record_in_db:
        with session_scope() as s:
            s.merge(PersonaEngineConfigRow(version=cfg.version, config=cfg.model_dump(), config_sha256=rec["config_sha256"],
                                           git_commit=rec["git_commit"], frozen=True,
                                           frozen_at=datetime.now(timezone.utc), note=note))
    return rec


def load_config(version: str | None = None, *, config_dir=None, require_frozen: bool = False) -> PersonaEngineConfig:
    """Load a frozen version (verifying its hash) or the in-code default (development only)."""
    if version is None:
        version = default_config().version
    p = frozen_path(version, config_dir)
    if p.exists():
        rec = json.loads(p.read_text(encoding="utf-8"))
        cfg = PersonaEngineConfig(**rec["config"])
        if cfg.sha256() != rec["config_sha256"]:
            raise ConfigTampered(f"frozen config {version!r} no longer matches its recorded hash")
        return cfg
    if require_frozen:
        raise ConfigNotFrozen(f"persona-engine config {version!r} is not frozen; run scripts/freeze_persona_config.py")
    cfg = default_config()
    if cfg.version != version:
        raise FileNotFoundError(f"unknown persona-engine config version {version!r}")
    return cfg


def is_frozen(version: str, config_dir=None) -> bool:
    return frozen_path(version, config_dir).exists()


def new_version_from(cfg: PersonaEngineConfig, new_version: str, **changes) -> PersonaEngineConfig:
    """Create an UNFROZEN successor version (e.g. after a documented bug fix)."""
    if new_version == cfg.version:
        raise ValueError("new version must differ from the base version")
    return cfg.model_copy(update={"version": new_version, **changes}, deep=True)
