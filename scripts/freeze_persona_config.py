"""Freeze the Persona Engine parameters (end of week 3). Records version, config hash, git commit, timestamp.

  python scripts/freeze_persona_config.py --note "week-3 freeze"
A frozen version can never be overwritten; a bug fix needs a NEW version (--version primary-v2).
"""
import argparse
import json

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--version", default=None, help="version label (default: the config version in code)")
ap.add_argument("--note", default="")
a = ap.parse_args()
boot()
from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.freeze import freeze_config  # noqa: E402

cfg = default_config()
if a.version:
    cfg = cfg.model_copy(update={"version": a.version})
rec = freeze_config(cfg, note=a.note)
print(json.dumps({k: rec[k] for k in ("version", "config_sha256", "git_commit", "frozen_at")}, indent=2))
print("Record this git commit hash in the report.")
