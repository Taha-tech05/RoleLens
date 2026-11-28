"""KB loader: size, quality gate, label mapping, per-heuristic coverage."""
from __future__ import annotations

from collections import defaultdict

from app.services.ux_agent.kb_loader import (
    REQUIRED_KINDS,
    heuristic_title,
    heuristic_to_label,
    label_to_heuristic,
    load_kb,
    validate_kb,
)


def test_load_kb_returns_45_chunks():
    chunks = load_kb()
    assert len(chunks) == 45
    assert [c.chunk_id for c in chunks] == sorted(c.chunk_id for c in chunks)


def test_validate_kb_is_clean():
    assert validate_kb(load_kb()) == []


def test_label_and_heuristic_mapping():
    assert label_to_heuristic("H2") == "N2"
    assert label_to_heuristic("H10") == "N10"
    assert heuristic_to_label("N2") == "H2"
    assert heuristic_title("N2") == "Match between system and the real world"
    assert label_to_heuristic("none") is None
    assert label_to_heuristic("H11") is None
    assert label_to_heuristic("garbage") is None


def test_every_heuristic_has_all_four_kinds():
    kinds: dict[str, set[str]] = defaultdict(set)
    for chunk in load_kb():
        kinds[chunk.heuristic].add(chunk.kind)
    for number in range(1, 11):
        heuristic = f"N{number}"
        assert set(REQUIRED_KINDS) <= kinds[heuristic], f"{heuristic} missing kinds"


def test_duplicate_chunk_id_is_reported():
    chunks = load_kb()
    tampered = list(chunks)
    tampered[1] = chunks[0].model_copy()
    errors = validate_kb(tampered)
    assert "duplicate chunk ids" in errors
