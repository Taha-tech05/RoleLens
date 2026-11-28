"""Retrieval and critique evaluation for the T6 UX agent."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from app.core.config import get_settings

from .builder import critique
from .embedder import Embedder, get_embedder
from .kb_loader import label_to_heuristic
from .retrieval import rank_chunks
from .schemas import CritiqueRequest, KBChunk, RetrievedChunk

HEURISTICS = [f"N{i}" for i in range(1, 11)]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _query_for_item(item: dict[str, Any]) -> str:
    source = item.get("source") or ""
    visible = item.get("visible_page_info") or item.get("annotation_notes") or ""
    return f"{source} {visible}".strip()


def evaluate_retrieval(
    dataset: dict[str, Any],
    chunks: list[KBChunk],
    embedder: Embedder,
    k: int = 5,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in dataset.get("items", []):
        label = item.get("heuristic", "none")
        heuristic = label_to_heuristic(label)
        query = _query_for_item(item)
        top = rank_chunks(query, chunks, embedder, k=k)
        relevant = [chunk for chunk in chunks if heuristic is not None and chunk.heuristic == heuristic]
        hit = None if heuristic is None else int(any(chunk.heuristic == heuristic for chunk in top))
        chunk_recall = (
            None
            if heuristic is None or not relevant
            else len([chunk for chunk in top if chunk.heuristic == heuristic]) / len(relevant)
        )
        rows.append(
            {
                "item_id": item.get("item_id"),
                "label": label,
                "heuristic": heuristic,
                "hit_at_k": hit,
                "chunk_recall_at_k": None if chunk_recall is None else round(chunk_recall, 6),
                "top_k_chunk_ids": [chunk.chunk_id for chunk in top],
                "top_k_heuristics": [chunk.heuristic for chunk in top],
            }
        )

    labelled = [row for row in rows if row["hit_at_k"] is not None]
    by_heuristic: dict[str, dict[str, Any]] = {}
    for heuristic in HEURISTICS:
        subset = [row for row in labelled if row["heuristic"] == heuristic]
        if subset:
            by_heuristic[heuristic] = {
                "n": len(subset),
                "hit_at_k": round(_mean([float(row["hit_at_k"]) for row in subset]), 6),
                "chunk_recall_at_k": round(
                    _mean([float(row["chunk_recall_at_k"] or 0.0) for row in subset]), 6
                ),
            }
    summary = {
        "n_labelled": len(labelled),
        "n_clean": len(rows) - len(labelled),
        "hit_at_k": round(_mean([float(row["hit_at_k"]) for row in labelled]), 6),
        "chunk_recall_at_k": round(
            _mean([float(row["chunk_recall_at_k"] or 0.0) for row in labelled]), 6
        ),
        "by_heuristic": by_heuristic,
        "screens": rows,
    }
    return rows, summary


def evaluate_critique(
    dataset: dict[str, Any],
    chunks: list[KBChunk],
    embedder: Embedder,
    client: Any,
    k: int = 5,
    limit: int | None = None,
    screenshot_root: Path | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    items = list(dataset.get("items", []))
    if limit is not None:
        items = items[:limit]
    rows: list[dict[str, Any]] = []
    totals = {"tp": 0, "fp": 0, "fn": 0, "clean_fp": 0, "none_items": 0}
    by_heuristic: dict[str, dict[str, int]] = {
        heuristic: {"tp": 0, "fp": 0, "fn": 0} for heuristic in HEURISTICS
    }
    groundedness_by_reason: dict[str, int] = {}
    image_skipped_count = 0

    for item in items:
        label = item.get("heuristic", "none")
        label_heuristic = label_to_heuristic(label)
        query = _query_for_item(item)
        retrieval: list[RetrievedChunk] = rank_chunks(query, chunks, embedder, k=k)
        screenshot_path = None
        raw_screenshot = item.get("screenshot_path")
        if raw_screenshot:
            candidate = (screenshot_root / raw_screenshot) if screenshot_root else Path(raw_screenshot)
            if candidate.exists():
                screenshot_path = str(candidate)
        request = CritiqueRequest(
            dashboard=dataset.get("dataset", "ux_critique"),
            role=item.get("source") or "unknown",
            task_id=item.get("item_id"),
            task_description="Review this screen for Nielsen usability heuristic violations.",
            page_url=f"eval://{item.get('item_id')}",
            visible_text=item.get("visible_page_info") or "",
            elements=[],
            screenshot_path=screenshot_path,
            run_id=None,
            top_k=k,
        )
        response = critique(request, client=client, embedder=embedder, retrieval=retrieval)
        predicted = sorted(
            {
                finding.evidence.get("heuristic")
                for finding in response.findings
                if isinstance(finding.evidence, dict) and finding.evidence.get("heuristic")
            }
        )
        tp = int(label_heuristic is not None and label_heuristic in predicted)
        fp = len(set(predicted) - ({label_heuristic} if label_heuristic else set()))
        fn = int(label_heuristic is not None and label_heuristic not in predicted)
        clean_fp = int(label_heuristic is None and bool(predicted))

        totals["tp"] += tp
        totals["fp"] += fp
        totals["fn"] += fn
        totals["clean_fp"] += clean_fp
        if label_heuristic is None:
            totals["none_items"] += 1
        for heuristic in predicted:
            if heuristic != label_heuristic:
                by_heuristic[heuristic]["fp"] += 1
        if label_heuristic is not None:
            if label_heuristic in predicted:
                by_heuristic[label_heuristic]["tp"] += 1
            else:
                by_heuristic[label_heuristic]["fn"] += 1

        image_skipped = bool(response.counts.get("image_skipped", False))
        image_skipped_count += int(image_skipped)
        for key, value in response.counts.items():
            if key.startswith("dropped_") or key.startswith("flagged_"):
                groundedness_by_reason[key] = groundedness_by_reason.get(key, 0) + int(value)

        rows.append(
            {
                "item_id": item.get("item_id"),
                "label": label,
                "label_heuristic": label_heuristic,
                "predicted_heuristics": predicted,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "clean_fp": clean_fp,
                "n_findings": len(response.findings),
                "image_skipped": image_skipped,
                "groundedness_dropped": int(response.counts.get("dropped", 0)),
                "groundedness_flagged": int(response.counts.get("flagged", 0)),
                "llm_call_ids": response.llm_call_ids,
            }
        )

    precision = totals["tp"] / (totals["tp"] + totals["fp"]) if totals["tp"] + totals["fp"] else 0.0
    recall = totals["tp"] / (totals["tp"] + totals["fn"]) if totals["tp"] + totals["fn"] else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    for heuristic, counts in by_heuristic.items():
        p = counts["tp"] / (counts["tp"] + counts["fp"]) if counts["tp"] + counts["fp"] else 0.0
        r = counts["tp"] / (counts["tp"] + counts["fn"]) if counts["tp"] + counts["fn"] else 0.0
        counts["precision"] = round(p, 6)
        counts["recall"] = round(r, 6)
        counts["f1"] = round(2 * p * r / (p + r), 6) if p + r else 0.0

    summary = {
        "n_screens": len(rows),
        "tp": totals["tp"],
        "fp": totals["fp"],
        "fn": totals["fn"],
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1": round(f1, 6),
        "clean_false_positive_rate": round(totals["clean_fp"] / totals["none_items"], 6)
        if totals["none_items"]
        else 0.0,
        "by_heuristic": {key: value for key, value in by_heuristic.items() if any(value.values())},
        "groundedness": {
            "dropped": sum(int(row["groundedness_dropped"]) for row in rows),
            "flagged": sum(int(row["groundedness_flagged"]) for row in rows),
            "by_reason": groundedness_by_reason,
        },
        "image_skipped_count": image_skipped_count,
        "screens": rows,
    }
    return rows, summary


def evaluate_dataset(
    dataset_path: str | Path,
    chunks: list[KBChunk],
    embedder: Embedder | None = None,
    client: Any = None,
    k: int = 5,
    out_dir: str | Path | None = None,
    limit: int | None = None,
    preliminary: bool | None = None,
    screenshot_root: str | Path | None = None,
) -> dict[str, Any]:
    active_embedder = embedder or get_embedder()
    dataset = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    is_synthetic = bool(dataset.get("is_synthetic", False))
    if preliminary is None:
        preliminary = is_synthetic or "preliminary" in str(dataset_path).lower()
    retrieval_rows, retrieval_summary = evaluate_retrieval(dataset, chunks, active_embedder, k=k)
    critique_rows, critique_summary = evaluate_critique(
        dataset,
        chunks,
        active_embedder,
        client,
        k=k,
        limit=limit,
        screenshot_root=Path(screenshot_root) if screenshot_root else None,
    )
    settings = get_settings()
    metrics = {
        "dataset": dataset.get("dataset"),
        "version": dataset.get("version"),
        "is_synthetic": is_synthetic,
        "preliminary": bool(preliminary),
        "k": k,
        "n_screens": len(critique_rows),
        "retrieval": retrieval_summary,
        "critique": critique_summary,
        "groundedness": critique_summary["groundedness"],
        "image_skipped_count": critique_summary["image_skipped_count"],
        "screens": critique_rows,
        "config": {
            "embedder": active_embedder.model,
            "embedding_dim": active_embedder.dim,
            "llm_provider": settings.llm_provider,
            "llm_model": settings.llm_model,
            "top_k": k,
        },
    }
    if out_dir is not None:
        write_evaluation(metrics, out_dir)
    return metrics


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value
                    for key, value in row.items()
                }
            )


def write_evaluation(metrics: dict[str, Any], out_dir: str | Path) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    _write_csv(out / "per_screen.csv", metrics.get("screens", []))
    _write_csv(out / "retrieval.csv", metrics.get("retrieval", {}).get("screens", []))
    heuristic_rows = [
        {"heuristic": heuristic, **counts}
        for heuristic, counts in metrics.get("critique", {}).get("by_heuristic", {}).items()
    ]
    _write_csv(out / "per_heuristic.csv", heuristic_rows)
    return out
