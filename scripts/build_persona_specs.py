"""T5 persona-spec tooling: draft specs, build the synthetic label set, confirm drafts."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from _boot import ROOT

FORMS_DIR = ROOT / "eval" / "datasets" / "persona_spec" / "forms"
DATASET_PATH = ROOT / "eval" / "datasets" / "persona_spec" / "persona_spec_set_v0.1.0-synthetic.json"
VERSION = "v0.1.0-synthetic"
CONSTRAINT_SLOTS = 3
SUGGESTED_TASK_SLOTS = 2
CONSTRAINT_CODES = {"reading_budget", "vocabulary_filter", "icon_gating", "patience_budget", "none"}
NARRATIVE_THEMES = {"low_literacy", "low_digital_skill", "mixed", "none"}
TASK_LABELS = {"confirm", "reject"}
ALLOWED_OUTCOME_TYPES = {"url", "text"}


def _read_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_json(path: Path, payload: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_forms(forms_dir: Path) -> list[dict[str, Any]]:
    paths = sorted(Path(forms_dir).glob("of-*.json"))
    if len(paths) != 10:
        raise ValueError(f"expected 10 synthetic owner forms in {forms_dir}, found {len(paths)}")
    records = []
    for path in paths:
        payload = _read_json(path)
        if not isinstance(payload, dict) or set(payload) != {"form", "gold"}:
            raise ValueError(f"{path.name} must contain exactly 'form' and 'gold'")
        form, gold = payload["form"], payload["gold"]
        if not isinstance(form, dict) or not isinstance(gold, dict):
            raise ValueError(f"{path.name}: form and gold must be objects")
        if form.get("form_id") != path.stem or form.get("dashboard") != "dashboard_a":
            raise ValueError(f"{path.name}: form_id and dashboard must match the file and dashboard_a")
        if form.get("role") not in {"patient", "doctor"}:
            raise ValueError(f"{path.name}: role must be patient or doctor")
        for key in ("comfort_with_tables", "comfort_with_icons", "error_tolerance"):
            if form.get(key) not in {"low", "medium", "high"}:
                raise ValueError(f"{path.name}: invalid level for {key}")
        codes = gold.get("constraints")
        if not isinstance(codes, list) or len(codes) > CONSTRAINT_SLOTS:
            raise ValueError(f"{path.name}: constraints must be a list of at most {CONSTRAINT_SLOTS}")
        if not all(isinstance(code, str) and code in CONSTRAINT_CODES for code in codes):
            raise ValueError(f"{path.name}: unknown constraint code")
        if gold.get("narrative_theme") not in NARRATIVE_THEMES:
            raise ValueError(f"{path.name}: unknown narrative theme")
        tasks = gold.get("suggested_tasks")
        if not isinstance(tasks, list) or len(tasks) < SUGGESTED_TASK_SLOTS:
            raise ValueError(f"{path.name}: need at least {SUGGESTED_TASK_SLOTS} suggested task labels")
        for task in tasks[:SUGGESTED_TASK_SLOTS]:
            if not isinstance(task, dict) or task.get("label") not in TASK_LABELS:
                raise ValueError(f"{path.name}: invalid suggested task label")
            if not isinstance(task.get("description_hint"), str) or not task["description_hint"].strip():
                raise ValueError(f"{path.name}: missing task hint")
        records.append(payload)
    return records


def _prompt_view(form: dict[str, Any], task_hint: str | None = None) -> str:
    from app.core.security import wrap_untrusted

    fields = (
        "form_id", "dashboard", "role", "audience_description", "tasks", "known_terms",
        "unfamiliar_terms", "comfort_with_tables", "comfort_with_icons", "error_tolerance", "extra_notes",
    )
    view = {key: form.get(key) for key in fields}
    if task_hint is not None:
        view["task_hint"] = task_hint
    return wrap_untrusted(json.dumps(view, ensure_ascii=False, sort_keys=True))


def _item(form_id: str, field: str, label: str, prompt_view: str) -> dict[str, Any]:
    return {
        "item_id": f"ps-{form_id}-{field.replace('.', '-')}",
        "form_id": form_id,
        "field": field,
        "prompt_view": prompt_view,
        "label": label,
        "gold_label": label,
        "annotation_notes": f"Synthetic owner form {form_id}; score {field} from the prompt view only.",
        "is_synthetic": True,
    }


def build_items(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for record in records:
        form, gold = record["form"], record["gold"]
        form_id = form["form_id"]
        codes = list(gold["constraints"])
        for slot in range(CONSTRAINT_SLOTS):
            code = codes[slot] if slot < len(codes) else "none"
            field = f"constraints.{slot}"
            items.append(_item(form_id, field, code, _prompt_view(form)))
        items.append(_item(form_id, "narrative", gold["narrative_theme"], _prompt_view(form)))
        for slot, task in enumerate(gold["suggested_tasks"][:SUGGESTED_TASK_SLOTS]):
            field = f"suggested_task.{slot}"
            items.append(_item(form_id, field, task["label"], _prompt_view(form, task["description_hint"])))
    return items


def build_dataset(records: list[dict[str, Any]]) -> Any:
    from app.services.evaluation.labels import DatasetFile

    return DatasetFile(
        dataset="persona_spec",
        version=VERSION,
        is_synthetic=True,
        description="Decomposed persona-spec labels from synthetic owner forms.",
        provenance="SYNTHETIC: ten authored owner forms; labels assigned by construction, not real annotation data.",
        annotation_instructions="eval/datasets/persona_spec/ANNOTATION_INSTRUCTIONS.md",
        items=build_items(records),
    )


def build_draft_payload(paths: list[Path], crawl_path: Path | None, levels: list[str], suggest_tasks: bool) -> list[dict[str, Any]]:
    from app.services.persona_spec_builder.builder import draft_all
    from app.services.persona_spec_builder.schemas import CrawlSummary, OwnerForm

    crawl = CrawlSummary(**_read_json(crawl_path)) if crawl_path else None
    responses = []
    for path in paths:
        payload = _read_json(path)
        form_data = payload["form"] if isinstance(payload, dict) and "form" in payload else payload
        form = OwnerForm(**form_data)
        responses.append(draft_all(form=form, crawl_summary=crawl, levels=levels, suggest_tasks=suggest_tasks).model_dump())
    return responses


def _draft_entries(payload: Any) -> list[tuple[str, str, dict[str, Any]]]:
    if isinstance(payload, dict) and isinstance(payload.get("drafts"), list):
        responses = [payload]
    elif isinstance(payload, list):
        responses = payload
    else:
        raise ValueError("drafts file must be a DraftResponse object or a list of them")
    entries = []
    for response in responses:
        form_id = str(response.get("form_id", "unknown"))
        for draft in response.get("drafts", []):
            if not isinstance(draft, dict):
                raise ValueError("each draft must be an object")
            spec = draft.get("spec") or {}
            level = str(spec.get("literacy") or spec.get("digital_skill") or "low")
            entries.append((form_id, level, draft))
    return entries


def _approved(decisions: dict[str, Any] | None, key: str) -> bool:
    return True if decisions is None else decisions.get(key) is True


def _validated_suggestion(suggestion: Any) -> tuple[bool, Any]:
    from app.services.tasks.validation import normalize_expected_outcome

    if not isinstance(suggestion, dict):
        return False, "invalid_suggestion"
    if suggestion.get("needs_owner_outcome", True):
        return False, "needs_owner_outcome"
    outcome = suggestion.get("expected_outcome")
    if not isinstance(outcome, dict) or not outcome:
        return False, "missing_expected_outcome"
    if not isinstance(suggestion.get("description"), str) or not suggestion["description"].strip():
        return False, "missing_description"
    try:
        normalized = normalize_expected_outcome(outcome)
    except (TypeError, ValueError):
        return False, "invalid_expected_outcome"
    if normalized["type"] not in ALLOWED_OUTCOME_TYPES:
        return False, "unsupported_outcome_type"
    return True, normalized


def confirm_drafts(payload: Any, decisions: dict[str, Any] | None = None) -> dict[str, Any]:
    from app.schemas.persona import PersonaSpec
    from app.schemas.task import Task

    confirmed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for form_id, level, draft in _draft_entries(payload):
        spec_key = f"{form_id}:{level}:spec"
        if not _approved(decisions, spec_key):
            rejected.append({"key": spec_key, "reason": "owner_did_not_approve"})
            continue
        spec = PersonaSpec(**(draft.get("spec") or {}))
        spec.confirmed_by_owner = True
        tasks = []
        for index, suggestion in enumerate(draft.get("suggested_tasks") or []):
            task_key = f"{form_id}:{level}:suggested_task:{index}"
            valid, detail = _validated_suggestion(suggestion)
            if not valid:
                rejected.append({"key": task_key, "reason": detail})
                continue
            if not _approved(decisions, task_key):
                rejected.append({"key": task_key, "reason": "owner_did_not_approve"})
                continue
            task = Task(
                task_id=f"t5-{form_id}-{level}-{index + 1:02d}",
                dashboard=spec.dashboard or "dashboard_a",
                role=spec.role,
                description=suggestion["description"],
                expected_outcome=detail,
                max_steps=35,
            )
            tasks.append(task.model_dump())
        confirmed.append({
            "form_id": form_id,
            "level": level,
            "persona_spec": spec.model_dump(),
            "tasks": tasks,
        })
    return {"confirmed": confirmed, "rejected": rejected}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    draft = sub.add_parser("draft", help="generate persona drafts from owner forms")
    draft.add_argument("--forms-dir", type=Path, default=FORMS_DIR)
    draft.add_argument("--form", type=Path, action="append", default=[])
    draft.add_argument("--crawl-summary", type=Path)
    draft.add_argument("--levels", nargs="+", default=["low", "high"])
    draft.add_argument("--no-suggest-tasks", action="store_true")
    draft.add_argument("--out", type=Path, default=FORMS_DIR.parent / "drafts.json")

    build = sub.add_parser("build-dataset", help="build the synthetic persona-spec label set offline")
    build.add_argument("--forms-dir", type=Path, default=FORMS_DIR)
    build.add_argument("--out", type=Path, default=DATASET_PATH)

    confirm = sub.add_parser("confirm", help="filter and confirm drafts without writing to any service")
    confirm.add_argument("--drafts", type=Path, required=True)
    confirm.add_argument("--decisions", type=Path)
    confirm.add_argument("--out", type=Path, default=FORMS_DIR.parent / "confirmed_drafts.json")

    args = parser.parse_args(argv)

    if args.command == "draft":
        paths = args.form or sorted(args.forms_dir.glob("of-*.json"))
        if not paths:
            raise ValueError("no owner forms found")
        responses = build_draft_payload(paths, args.crawl_summary, args.levels, not args.no_suggest_tasks)
        _write_json(args.out, responses)
        print(f"drafts: {sum(len(r.get('drafts', [])) for r in responses)} from {len(paths)} forms -> {args.out}")
    elif args.command == "build-dataset":
        records = load_forms(args.forms_dir)
        ds = build_dataset(records)
        from app.services.evaluation.labels import save_dataset
        save_dataset(ds, args.out)
        print(f"dataset: {len(ds.items)} items from {len(records)} forms -> {args.out}")
    else:
        payload = _read_json(args.drafts)
        decisions = _read_json(args.decisions) if args.decisions else None
        result = confirm_drafts(payload, decisions)
        _write_json(args.out, result)
        accepted = sum(len(entry["tasks"]) for entry in result["confirmed"])
        print(f"confirmed: {len(result['confirmed'])} specs, {accepted} tasks; rejected {len(result['rejected'])} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
