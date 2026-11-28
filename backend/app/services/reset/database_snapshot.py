"""Snapshot registration (A2 5.2). Real dumps come from Taha/Hasan; this module only records which snapshot is
approved for a dashboard and its checksum, and offers a file-copy strategy for SQLite-backed sites."""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

from app.database.connection import session_scope
from app.database.models import Snapshot


def file_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def register_snapshot(dashboard: str, label: str, source_path: str | None = None,
                      is_synthetic_fixture: bool = False) -> str:
    """Record an approved seed snapshot; returns its snapshot_id (dashboard:sha-prefix)."""
    sha = file_sha256(source_path) if source_path and Path(source_path).is_file() else None
    sid = f"{dashboard}:{(sha or 'external')[:12]}"
    with session_scope() as s:
        s.merge(Snapshot(snapshot_id=sid, dashboard=dashboard, label=label, source_path=source_path, sha256=sha,
                         is_synthetic_fixture=is_synthetic_fixture))
    return sid


def restore_sqlite_file(seed_path: str | Path, live_path: str | Path) -> None:
    """Replace the live SQLite file with the pristine seed (never reuses modified state)."""
    live = Path(live_path)
    for suffix in ("-wal", "-shm", "-journal"):
        Path(str(live) + suffix).unlink(missing_ok=True)
    shutil.copyfile(seed_path, live)
