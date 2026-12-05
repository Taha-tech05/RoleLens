"""Evaluation datasets, annotation comparison and Cohen's kappa (A7)."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

NIELSEN = {
    "H1": "Visibility of system status", "H2": "Match between system and the real world",
    "H3": "User control and freedom", "H4": "Consistency and standards", "H5": "Error prevention",
    "H6": "Recognition rather than recall", "H7": "Flexibility and efficiency of use",
    "H8": "Aesthetic and minimalist design", "H9": "Help users recognize, diagnose, and recover from errors",
    "H10": "Help and documentation",
}
UX_LABELS = list(NIELSEN) + ["none"]


# ------------------------------------------------------------------ schemas
class JudgeItem(BaseModel):
    item_id: str
    task_description: str
    expected_outcome: dict
    final_state_evidence: dict
    agent_claim: str | None = None              # what the agent SAID (never used as ground truth)
    ground_truth: Literal["success", "failure"]
    evidence_source: Literal["url", "text", "db"]
    annotation_notes: str = ""
    is_synthetic: bool = True


class UXItem(BaseModel):
    item_id: str
    screenshot_path: str
    visible_page_info: str
    heuristic: str                               # H1..H10 or "none"
    annotation_notes: str = ""
    source: str = ""
    is_synthetic: bool = True


class DatasetFile(BaseModel):
    dataset: str
    version: str
    is_synthetic: bool
    description: str
    provenance: str
    annotation_instructions: str = "eval/datasets/ANNOTATION_INSTRUCTIONS.md"
    items: list[dict] = Field(default_factory=list)


# ------------------------------------------------------------------ IO + quality
def save_dataset(ds: DatasetFile, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ds.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
    items = ds.items
    if items:
        with p.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(items[0].keys()))
            w.writeheader()
            for it in items:
                w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in it.items()})


def load_dataset(path: str | Path) -> DatasetFile:
    return DatasetFile(**json.loads(Path(path).read_text(encoding="utf-8")))


def validate_dataset(ds: DatasetFile, min_items: int = 50) -> dict:
    model = JudgeItem if ds.dataset == "judge" else UXItem
    items = [model(**i) for i in ds.items]                      # schema validation (raises on bad items)
    ids = [i.item_id for i in items]
    errors: list[str] = []
    if len(items) < min_items:
        errors.append(f"only {len(items)} items (< {min_items})")
    if len(set(ids)) != len(ids):
        errors.append("duplicate item ids")
    if ds.dataset == "judge":
        c = Counter(i.ground_truth for i in items)
        if not (c["success"] and c["failure"]):
            errors.append("needs both success and failure cases")
        dist = dict(c)
    else:
        c = Counter("none" if i.heuristic == "none" else "violation" for i in items)
        if not (c["none"] and c["violation"]):
            errors.append("needs both violation and 'none' cases")
        bad = [i.heuristic for i in items if i.heuristic not in UX_LABELS]
        if bad:
            errors.append(f"unknown heuristic labels {set(bad)}")
        dist = dict(c)
    return {"dataset": ds.dataset, "version": ds.version, "n": len(items), "distribution": dist,
            "is_synthetic": ds.is_synthetic, "ok": not errors, "errors": errors}


# ------------------------------------------------------------------ Cohen's kappa + annotation workflow
def cohen_kappa(a: list[str], b: list[str]) -> dict:
    """Cohen's kappa for two annotators over categorical labels."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equal-length, non-empty label lists")
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[k] / n) * (cb[k] / n) for k in set(ca) | set(cb))
    kappa = 1.0 if pe == 1 and po == 1 else (float("nan") if pe == 1 else (po - pe) / (1 - pe))
    return {"n": n, "agreement": po, "expected_agreement": pe, "kappa": kappa,
            "disagreements": sum(x != y for x, y in zip(a, b))}


def compare_annotations(first: dict[str, str], second: dict[str, str]) -> dict:
    """Annotations are {item_id: label}. Compares ONLY items both annotators labelled. Originals are never modified."""
    common = sorted(set(first) & set(second))
    if not common:
        raise ValueError("no common items")
    a, b = [first[i] for i in common], [second[i] for i in common]
    res = cohen_kappa(a, b)
    res["disagreement_items"] = [{"item_id": i, "first": first[i], "second": second[i]}
                                 for i in common if first[i] != second[i]]
    res["only_in_first"], res["only_in_second"] = sorted(set(first) - set(second)), sorted(set(second) - set(first))
    return res


def resolve(first: dict[str, str], second: dict[str, str], resolutions: dict[str, str]) -> dict[str, str]:
    """Final labels: agreed items keep their label; disagreements MUST be resolved explicitly (after kappa is computed)."""
    final: dict[str, str] = {}
    for i in sorted(set(first) & set(second)):
        if first[i] == second[i]:
            final[i] = first[i]
        elif i in resolutions:
            final[i] = resolutions[i]
        else:
            raise ValueError(f"disagreement on {i!r} has no resolution")
    return final


def read_annotation_csv(path: str | Path, id_col: str = "item_id", label_col: str = "label") -> dict[str, str]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return {r[id_col]: r[label_col].strip() for r in csv.DictReader(f) if r.get(label_col, "").strip()}


def annotation_template(items: list[dict], path: str | Path, show_cols: list[str], annotator: str) -> None:
    """Blank sheet for an INDEPENDENT annotator: shows item content only, never the first annotator's label."""
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", *show_cols, "label", "note", "annotator"])
        w.writeheader()
        for it in items:
            row = {"item_id": it["item_id"], "label": "", "note": "", "annotator": annotator}
            row.update({c: json.dumps(it[c]) if isinstance(it[c], (dict, list)) else it[c] for c in show_cols})
            w.writerow(row)


def weighted_kappa(a: list[int], b: list[int], categories: list[int], weights: str = "quadratic") -> dict:
    """Weighted Cohen's kappa for ordinal ratings (e.g. rubric scores 1-3). weights: 'quadratic' or 'linear'."""
    if len(a) != len(b) or not a:
        raise ValueError("need two equal-length, non-empty rating lists")
    k, n = len(categories), len(a)
    idx = {c: i for i, c in enumerate(categories)}
    obs = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        obs[idx[x]][idx[y]] += 1 / n
    ra = [sum(obs[i]) for i in range(k)]
    rb = [sum(obs[i][j] for i in range(k)) for j in range(k)]

    def w(i, j):
        d = abs(i - j) / (k - 1) if k > 1 else 0.0
        return d * d if weights == "quadratic" else d
    num = sum(w(i, j) * obs[i][j] for i in range(k) for j in range(k))
    den = sum(w(i, j) * ra[i] * rb[j] for i in range(k) for j in range(k))
    kappa = 1.0 if den == 0 and num == 0 else (float("nan") if den == 0 else 1 - num / den)
    return {"n": n, "weights": weights, "kappa": kappa, "exact_agreement": sum(x == y for x, y in zip(a, b)) / n}
