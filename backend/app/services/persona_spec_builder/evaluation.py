"""Validation and accuracy helpers for the persona spec annotation set (T5)."""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

from pydantic import ValidationError

from app.services.evaluation.labels import DatasetFile

CONSTRAINT_FIELD = re.compile(r"^constraints\.\d+$")
SUGGESTED_TASK_FIELD = re.compile(r"^suggested_task\.\d+$")
MIN_ITEMS = 50


def _coerce_dataset(ds: DatasetFile | dict) -> DatasetFile:
    if isinstance(ds, DatasetFile):
        return ds
    data = dict(ds)
    data.setdefault("dataset", "")
    data.setdefault("version", "")
    data.setdefault("is_synthetic", False)
    data.setdefault("description", "")
    data.setdefault("provenance", "")
    data.setdefault("items", [])
    return DatasetFile(**data)


def validate_persona_spec_dataset(ds: DatasetFile | dict) -> dict:
    try:
        dataset = _coerce_dataset(ds)
    except (TypeError, ValueError, ValidationError) as exc:
        return {
            "dataset": "",
            "version": "",
            "n": 0,
            "distribution": {},
            "is_synthetic": False,
            "ok": False,
            "errors": [f"invalid dataset: {exc}"],
        }

    errors: list[str] = []
    items = dataset.items
    if dataset.dataset != "persona_spec":
        errors.append("dataset must be 'persona_spec'")
    if len(items) < MIN_ITEMS:
        errors.append(f"only {len(items)} items (< {MIN_ITEMS})")

    ids: list[str] = []
    field_counts: Counter[str] = Counter()
    label_counts: Counter[str] = Counter()
    labels_by_field: dict[str, list[str]] = {"constraints": [], "narrative": [], "suggested_task": []}

    for index, raw_item in enumerate(items):
        if not isinstance(raw_item, dict):
            errors.append(f"item {index} is not an object")
            continue
        item_id = raw_item.get("item_id")
        if not isinstance(item_id, str) or not item_id.strip():
            errors.append(f"item {index} has no non-empty item_id")
        else:
            ids.append(item_id)
        for key in ("label", "gold_label"):
            value = raw_item.get(key)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"item {index} has no non-empty {key}")
        field = raw_item.get("field")
        field_valid = isinstance(field, str) and bool(
            field == "narrative" or CONSTRAINT_FIELD.fullmatch(field) or SUGGESTED_TASK_FIELD.fullmatch(field)
        )
        if not field_valid:
            errors.append(f"item {index} has invalid field {field!r}")
        else:
            field_counts[field] += 1
            label = raw_item.get("label")
            if isinstance(label, str):
                label_counts[label] += 1
                group = field.split(".", 1)[0]
                labels_by_field.setdefault(group, []).append(label)
        prompt_view = raw_item.get("prompt_view")
        if not isinstance(prompt_view, str):
            errors.append(f"item {index} has no prompt_view string")
        elif "judge" in prompt_view.lower():
            errors.append(f"item {index} prompt_view contains 'judge'")

    if len(set(ids)) != len(ids):
        errors.append("duplicate item ids")
    all_labels = [raw.get("label") for raw in items if isinstance(raw, dict) and isinstance(raw.get("label"), str)]
    if "none" not in all_labels:
        errors.append("needs at least one 'none' label")
    if not any(label != "none" for label in labels_by_field["constraints"]):
        errors.append("needs at least one non-'none' constraint label")
    if not any(label != "none" for label in labels_by_field["narrative"]):
        errors.append("needs at least one non-'none' narrative label")
    if "confirm" not in labels_by_field["suggested_task"]:
        errors.append("needs at least one 'confirm' label")
    if "reject" not in labels_by_field["suggested_task"]:
        errors.append("needs at least one 'reject' label")

    return {
        "dataset": dataset.dataset,
        "version": dataset.version,
        "n": len(items),
        "distribution": {
            "fields": dict(sorted(field_counts.items())),
            "labels": dict(sorted(label_counts.items())),
        },
        "is_synthetic": dataset.is_synthetic,
        "ok": not errors,
        "errors": errors,
    }


def _field_group(item_id: str) -> str:
    if "." in item_id:
        return item_id.split(".", 1)[0]
    if "-constraints-" in item_id:
        return "constraints"
    if "-suggested_task-" in item_id:
        return "suggested_task"
    if "-narrative" in item_id:
        return "narrative"
    return item_id


def field_accuracy(predictions: dict[str, str], gold: dict[str, str]) -> dict:
    common = sorted(set(predictions) & set(gold))
    totals: Counter[str] = Counter()
    correct: Counter[str] = Counter()
    for item_id in common:
        group = _field_group(item_id)
        totals[group] += 1
        if predictions[item_id] == gold[item_id]:
            correct[group] += 1
    by_field = {group: correct[group] / totals[group] for group in sorted(totals)}
    overall = sum(correct.values()) / len(common) if common else 0.0
    macro = sum(by_field.values()) / len(by_field) if by_field else 0.0
    return {"overall": overall, "by_field": by_field, "macro": macro, "n": len(common)}
