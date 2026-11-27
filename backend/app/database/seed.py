"""Seeding helpers: load the committed evaluation datasets into `evaluation_items` (A7).

Dashboard seed data is NOT created here: the real seed scripts belong to Taha (A) and Hasan (B).
"""
from __future__ import annotations

from pathlib import Path

from app.core.config import REPO_DIR
from app.database.connection import session_scope
from app.database.models import EvaluationItem
from app.services.evaluation.labels import DatasetFile, load_dataset


def load_dataset_into_db(ds: DatasetFile) -> int:
    n = 0
    with session_scope() as s:
        for it in ds.items:
            gt = it.get("ground_truth") or it.get("heuristic")
            exists = (s.query(EvaluationItem).filter_by(dataset=ds.dataset, dataset_version=ds.version,
                                                        item_id=it["item_id"]).first())
            if exists is None:
                s.add(EvaluationItem(dataset=ds.dataset, dataset_version=ds.version, item_id=it["item_id"], payload=it,
                                     ground_truth=gt, source=it.get("source") or it.get("evidence_source"),
                                     is_synthetic=ds.is_synthetic))
                n += 1
    return n


def seed_all_datasets(root: Path | None = None) -> dict[str, int]:
    root = root or REPO_DIR / "eval" / "datasets"
    out: dict[str, int] = {}
    for sub in ("judge", "ux_critique"):
        for f in sorted((root / sub).glob("*.json")):
            out[f.name] = load_dataset_into_db(load_dataset(f))
    return out
