"""End-to-end evaluation on a tiny synthetic dataset (mock client only)."""
from __future__ import annotations

import json
from dataclasses import dataclass

from app.services.ux_agent.embedder import get_embedder
from app.services.ux_agent.evaluation import evaluate_dataset
from app.services.ux_agent.kb_loader import load_kb


@dataclass
class _Response:
    text: str
    call_id: str


class _EmptyFindingsClient:
    """Always returns a valid, empty findings list and never touches the network."""

    def __init__(self):
        self.calls = 0

    def complete(self, **kwargs):
        self.calls += 1
        return _Response(text='{"findings": []}', call_id=f"call-{self.calls}")


def _write_dataset(tmp_path):
    dataset = {
        "dataset": "ux_critique",
        "version": "0.0.1-test",
        "is_synthetic": True,
        "items": [
            {
                "item_id": "it-h2",
                "heuristic": "H2",
                "source": "clinic",
                "visible_page_info": "jargon and confusing labels everywhere",
                "is_synthetic": True,
            },
            {
                "item_id": "it-none",
                "heuristic": "none",
                "source": "clinic",
                "visible_page_info": "clean simple screen with plain wording",
                "is_synthetic": True,
            },
        ],
    }
    path = tmp_path / "dataset.json"
    path.write_text(json.dumps(dataset), encoding="utf-8")
    return path


def test_evaluate_dataset_writes_artifacts_and_summaries(tmp_path):
    path = _write_dataset(tmp_path)
    out_dir = tmp_path / "out"
    client = _EmptyFindingsClient()

    metrics = evaluate_dataset(
        path,
        load_kb(),
        embedder=get_embedder(),
        client=client,
        k=3,
        out_dir=out_dir,
    )

    for name in ("metrics.json", "per_screen.csv", "retrieval.csv", "per_heuristic.csv"):
        assert (out_dir / name).exists(), name

    assert client.calls == 2
    assert metrics["preliminary"] is True
    assert metrics["is_synthetic"] is True
    assert "hit_at_k" in metrics["retrieval"]
    assert "precision" in metrics["critique"]
    assert "recall" in metrics["critique"]
    assert "groundedness" in metrics
    assert "image_skipped_count" in metrics
    assert metrics["n_screens"] == 2
