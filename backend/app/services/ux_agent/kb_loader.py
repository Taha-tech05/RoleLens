"""Load and quality-check the Nielsen knowledge base (T6)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from app.core.config import REPO_DIR
from app.services.evaluation.labels import NIELSEN

from .schemas import ChunkKind, KBChunk, KBFile

DEFAULT_KB_PATH = REPO_DIR / "kb" / "nielsen.json"
MIN_CHUNKS = 40
MAX_CHUNKS = 50
REQUIRED_KINDS: tuple[ChunkKind, ...] = ("definition", "good_example", "bad_example", "dashboard_example")
FORBIDDEN_TERMS = ("shneiderman", "wcag", "axe-core", "planted", "dashboard b")
ALLOWED_SOURCES = {"nielsen"}


def heuristic_to_label(heuristic: str) -> str:
    """Map a KB heuristic id (N2) to the evaluation label used by Ali's set (H2)."""
    return f"H{heuristic[1:]}"


def label_to_heuristic(label: str) -> str | None:
    """Map H1..H10 to N1..N10; 'none' and unknown labels return None."""
    if label.startswith("H") and label[1:].isdigit():
        number = int(label[1:])
        if 1 <= number <= 10:
            return f"N{number}"
    return None


def heuristic_title(heuristic: str) -> str:
    return NIELSEN[heuristic_to_label(heuristic)]


def chunk_sha256(chunk: KBChunk) -> str:
    payload = f"{chunk.chunk_id}\n{chunk.heuristic}\n{chunk.text}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_kb(path: str | Path | None = None) -> list[KBChunk]:
    kb_path = Path(path) if path is not None else DEFAULT_KB_PATH
    data = json.loads(kb_path.read_text(encoding="utf-8"))
    parsed = KBFile.model_validate(data)
    return sorted(parsed.chunks, key=lambda c: c.chunk_id)


def validate_kb(chunks: list[KBChunk], min_chunks: int = MIN_CHUNKS, max_chunks: int = MAX_CHUNKS) -> list[str]:
    """Return a list of human-readable quality errors; empty means the KB is usable."""
    errors: list[str] = []
    if not (min_chunks <= len(chunks) <= max_chunks):
        errors.append(f"expected {min_chunks}-{max_chunks} chunks, found {len(chunks)}")

    ids = [c.chunk_id for c in chunks]
    if len(set(ids)) != len(ids):
        errors.append("duplicate chunk ids")
    texts = [c.text.strip().lower() for c in chunks]
    if len(set(texts)) != len(texts):
        errors.append("duplicate chunk texts")

    by_heuristic: dict[str, set[str]] = {}
    for chunk in chunks:
        by_heuristic.setdefault(chunk.heuristic, set()).add(chunk.kind)
        expected_title = heuristic_title(chunk.heuristic)
        if chunk.heuristic_title != expected_title:
            errors.append(f"{chunk.chunk_id}: title {chunk.heuristic_title!r} != {expected_title!r}")
        lowered = chunk.text.lower()
        for term in FORBIDDEN_TERMS:
            if term in lowered:
                errors.append(f"{chunk.chunk_id}: forbidden term {term!r}")
        if chunk.dashboard is not None and chunk.dashboard not in {"dashboard_a", "dashboard_b"}:
            errors.append(f"{chunk.chunk_id}: unknown dashboard {chunk.dashboard!r}")

    for heuristic in (f"N{i}" for i in range(1, 11)):
        kinds = by_heuristic.get(heuristic, set())
        missing = [kind for kind in REQUIRED_KINDS if kind not in kinds]
        if missing:
            errors.append(f"{heuristic}: missing kinds {missing}")
    return errors


def chunks_by_heuristic(chunks: list[KBChunk]) -> dict[str, list[KBChunk]]:
    grouped: dict[str, list[KBChunk]] = {}
    for chunk in chunks:
        grouped.setdefault(chunk.heuristic, []).append(chunk)
    return {key: sorted(value, key=lambda c: c.chunk_id) for key, value in sorted(grouped.items())}
