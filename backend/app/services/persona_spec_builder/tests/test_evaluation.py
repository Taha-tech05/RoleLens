import pytest

from app.services.evaluation.labels import DatasetFile
from app.services.persona_spec_builder.evaluation import field_accuracy, validate_persona_spec_dataset


def make_dataset():
    items = []
    for index in range(20):
        label = "none" if index == 0 else "appointment"
        items.append({
            "item_id": f"c-{index}",
            "form_id": "form-1",
            "field": f"constraints.{index}",
            "prompt_view": "Kindly describe familiarity with appointment and dosage.",
            "label": label,
            "gold_label": label,
            "annotation_notes": "",
            "is_synthetic": True,
        })
    for index in range(10):
        label = "none" if index == 0 else "low_literacy"
        items.append({
            "item_id": f"n-{index}",
            "form_id": "form-1",
            "field": "narrative",
            "prompt_view": "Write a short profile for a patient.",
            "label": label,
            "gold_label": label,
            "annotation_notes": "",
            "is_synthetic": True,
        })
    for index in range(20):
        label = "confirm" if index < 10 else "reject"
        items.append({
            "item_id": f"t-{index}",
            "form_id": "form-1",
            "field": f"suggested_task.{index}",
            "prompt_view": "Review the proposed follow-up action.",
            "label": label,
            "gold_label": label,
            "annotation_notes": "",
            "is_synthetic": True,
        })
    return DatasetFile(
        dataset="persona_spec",
        version="v0.1.0-synthetic",
        is_synthetic=True,
        description="Synthetic persona spec labels",
        provenance="synthetic",
        items=items,
    )


def test_validate_persona_spec_dataset_accepts_valid_dataset():
    result = validate_persona_spec_dataset(make_dataset())

    assert result["ok"] is True
    assert result["errors"] == []
    assert result["n"] == 50
    assert result["dataset"] == "persona_spec"


def test_validate_persona_spec_dataset_accepts_dict_input():
    result = validate_persona_spec_dataset(make_dataset().model_dump())

    assert result["ok"] is True


def test_validate_persona_spec_dataset_rejects_bad_fields():
    dataset = make_dataset()
    dataset.items[0]["field"] = "role"
    dataset.items[1]["prompt_view"] = "Use the judge outcome"
    result = validate_persona_spec_dataset(dataset)

    assert result["ok"] is False
    assert any("invalid field" in error for error in result["errors"])
    assert any("judge" in error for error in result["errors"])


def test_validate_persona_spec_dataset_requires_coverage():
    dataset = make_dataset()
    for item in dataset.items:
        if item["field"].startswith("suggested_task."):
            item["label"] = "confirm"
            item["gold_label"] = "confirm"
    result = validate_persona_spec_dataset(dataset)

    assert result["ok"] is False
    assert any("reject" in error for error in result["errors"])


def test_field_accuracy_over_common_ids_by_prefix():
    gold = {
        "constraints.f1.0": "appointment",
        "constraints.f1.1": "none",
        "narrative.f1": "low_literacy",
        "suggested_task.f1.0": "confirm",
        "suggested_task.f1.1": "reject",
        "constraints.f2.0": "dosage",
    }
    predictions = {
        "constraints.f1.0": "prescription",
        "constraints.f1.1": "none",
        "narrative.f1": "mixed",
        "suggested_task.f1.0": "confirm",
        "suggested_task.f1.1": "reject",
    }

    result = field_accuracy(predictions, gold)

    assert result["n"] == 5
    assert result["overall"] == 0.6
    assert result["by_field"] == {"constraints": 0.5, "narrative": 0.0, "suggested_task": 1.0}
    assert result["macro"] == 0.5


def test_field_accuracy_with_no_common_ids():
    assert field_accuracy({"a.x": "yes"}, {"b.x": "yes"}) == {
        "overall": 0.0,
        "by_field": {},
        "macro": 0.0,
        "n": 0,
    }


def test_field_accuracy_groups_generated_dataset_item_ids():
    gold = {
        "ps-of-01-constraints-0": "reading_budget",
        "ps-of-01-narrative": "low_literacy",
        "ps-of-01-suggested_task-0": "confirm",
    }
    predictions = {
        "ps-of-01-constraints-0": "vocabulary_filter",
        "ps-of-01-narrative": "low_literacy",
        "ps-of-01-suggested_task-0": "confirm",
    }

    result = field_accuracy(predictions, gold)

    assert result["by_field"] == {
        "constraints": 0.0,
        "narrative": 1.0,
        "suggested_task": 1.0,
    }
    assert result["overall"] == pytest.approx(2 / 3)
