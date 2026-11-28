#!/usr/bin/env python3
"""Validate the PRIVATE Dashboard A planted-issue dataset.

Stdlib only. Run from anywhere:

    python data/planted_issues/dashboard_a/validate.py

Exits 0 when every check passes, 1 otherwise.
"""

import json
import sys
from collections import Counter
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WORKTREE_ROOT = Path(__file__).resolve().parents[3]

ISSUES_PATH = BASE_DIR / "planted_issues.json"
CLEAN_PATH = BASE_DIR / "clean_screens.json"
TASKS_PATH = BASE_DIR / "tasks.json"

DASHBOARD = "dashboard-a"
ALLOWED_ROLES = {"patient", "doctor"}
ALLOWED_PAGES = {
    "/login",
    "/patient",
    "/patient/records",
    "/patient/book",
    "/doctor",
    "/doctor/patients",
    "/doctor/appointments",
}
ALLOWED_TYPES = {
    "medical_jargon",
    "icon_only_button",
    "hidden_menu",
    "hover_only_menu",
    "dead_button",
    "broken_flow",
    "ambiguous_label",
    "missing_feedback",
    "inconsistent_navigation",
}
ALLOWED_FLAGS = {
    "MEDICAL_JARGON",
    "ICON_ONLY_BUTTON",
    "HIDDEN_CONTROL",
    "HOVER_ONLY_MENU",
    "DEAD_CONTROL",
    "BROKEN_FLOW",
    "AMBIGUOUS_LABEL",
    "MISSING_FEEDBACK",
    "INCONSISTENT_NAV",
}
TYPE_TO_FLAG = {
    "medical_jargon": "MEDICAL_JARGON",
    "icon_only_button": "ICON_ONLY_BUTTON",
    "hidden_menu": "HIDDEN_CONTROL",
    "hover_only_menu": "HOVER_ONLY_MENU",
    "dead_button": "DEAD_CONTROL",
    "broken_flow": "BROKEN_FLOW",
    "ambiguous_label": "AMBIGUOUS_LABEL",
    "missing_feedback": "MISSING_FEEDBACK",
    "inconsistent_navigation": "INCONSISTENT_NAV",
}
OUTCOME_TYPES = {"url", "text", "db"}

ISSUE_REQUIRED = [
    "issue_id",
    "dashboard",
    "role",
    "page",
    "element",
    "type",
    "flag_name",
    "expected_effect",
    "target_component",
    "clean_counterpart_id",
]
CLEAN_REQUIRED = ["clean_id", "page", "element", "description", "matched_issue_id"]
TASK_REQUIRED = ["task_id", "dashboard", "role", "description", "expected_outcome", "max_steps"]

errors = []


def err(message):
    errors.append(message)


def load_json(path):
    try:
        with path.open(encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        err("missing file: {}".format(path))
    except json.JSONDecodeError as exc:
        err("invalid JSON in {}: {}".format(path.name, exc))
    return None


def is_nonempty_str(value):
    return isinstance(value, str) and value.strip() != ""


def check_required(obj, fields, label):
    for field in fields:
        if field not in obj:
            err("{} missing field '{}'".format(label, field))
        elif field in ("max_steps", "expected_outcome"):
            continue
        elif not is_nonempty_str(obj[field]):
            err("{} has empty field '{}'".format(label, field))


def validate_issues(issues):
    if not isinstance(issues, list):
        err("planted_issues.json must contain a JSON array")
        return
    if len(issues) < 25:
        err("issue count {} is below the required minimum of 25".format(len(issues)))
    if len(issues) != 30:
        err("expected exactly 30 issues, found {}".format(len(issues)))

    seen_ids = set()
    for index, issue in enumerate(issues):
        label = "issue[{}]".format(index)
        if not isinstance(issue, dict):
            err("{} is not an object".format(label))
            continue
        if "issue_id" in issue and is_nonempty_str(issue["issue_id"]):
            label = "issue '{}'".format(issue["issue_id"])
        check_required(issue, ISSUE_REQUIRED, label)

        issue_id = issue.get("issue_id")
        if is_nonempty_str(issue_id):
            if issue_id in seen_ids:
                err("duplicate issue_id '{}'".format(issue_id))
            seen_ids.add(issue_id)

        if issue.get("dashboard") != DASHBOARD:
            err("{} dashboard must be '{}'".format(label, DASHBOARD))
        if issue.get("role") not in ALLOWED_ROLES:
            err("{} has invalid role '{}'".format(label, issue.get("role")))
        if issue.get("page") not in ALLOWED_PAGES:
            err("{} has invalid page '{}'".format(label, issue.get("page")))
        if issue.get("type") not in ALLOWED_TYPES:
            err("{} has invalid type '{}'".format(label, issue.get("type")))
        if issue.get("flag_name") not in ALLOWED_FLAGS:
            err("{} has invalid flag_name '{}'".format(label, issue.get("flag_name")))
        expected_flag = TYPE_TO_FLAG.get(issue.get("type"))
        if expected_flag and issue.get("flag_name") != expected_flag:
            err(
                "{} type '{}' should map to flag '{}', found '{}'".format(
                    label, issue.get("type"), expected_flag, issue.get("flag_name")
                )
            )

        target = issue.get("target_component")
        if is_nonempty_str(target):
            target_path = WORKTREE_ROOT / target
            if not target_path.is_file():
                err("{} target_component does not exist: {}".format(label, target))

    return seen_ids


def validate_clean(clean_screens, issue_ids):
    if not isinstance(clean_screens, list):
        err("clean_screens.json must contain a JSON array")
        return
    if len(clean_screens) != 30:
        err("expected exactly 30 clean screens, found {}".format(len(clean_screens)))

    seen_ids = set()
    matched = set()
    for index, clean in enumerate(clean_screens):
        label = "clean[{}]".format(index)
        if not isinstance(clean, dict):
            err("{} is not an object".format(label))
            continue
        if "clean_id" in clean and is_nonempty_str(clean["clean_id"]):
            label = "clean '{}'".format(clean["clean_id"])
        check_required(clean, CLEAN_REQUIRED, label)

        clean_id = clean.get("clean_id")
        if is_nonempty_str(clean_id):
            if clean_id in seen_ids:
                err("duplicate clean_id '{}'".format(clean_id))
            seen_ids.add(clean_id)

        if clean.get("page") not in ALLOWED_PAGES:
            err("{} has invalid page '{}'".format(label, clean.get("page")))

        matched_issue = clean.get("matched_issue_id")
        if is_nonempty_str(matched_issue):
            matched.add(matched_issue)
            if matched_issue not in issue_ids:
                err("{} matched_issue_id '{}' does not exist".format(label, matched_issue))

    for issue_id in issue_ids:
        if issue_id not in matched:
            err("issue '{}' has no clean screen matching it".format(issue_id))


def validate_cross_links(issues, clean_screens):
    clean_by_id = {}
    for clean in clean_screens if isinstance(clean_screens, list) else []:
        if isinstance(clean, dict) and is_nonempty_str(clean.get("clean_id")):
            clean_by_id[clean["clean_id"]] = clean

    for issue in issues if isinstance(issues, list) else []:
        if not isinstance(issue, dict):
            continue
        counterpart = issue.get("clean_counterpart_id")
        if not is_nonempty_str(counterpart):
            continue
        if counterpart not in clean_by_id:
            err(
                "issue '{}' clean_counterpart_id '{}' does not exist".format(
                    issue.get("issue_id"), counterpart
                )
            )
            continue
        clean = clean_by_id[counterpart]
        if clean.get("matched_issue_id") != issue.get("issue_id"):
            err(
                "clean '{}' matched_issue_id '{}' does not point back to issue '{}'".format(
                    counterpart, clean.get("matched_issue_id"), issue.get("issue_id")
                )
            )
        if clean.get("page") != issue.get("page"):
            err(
                "clean '{}' page '{}' does not match issue '{}' page '{}'".format(
                    counterpart, clean.get("page"), issue.get("issue_id"), issue.get("page")
                )
            )


def validate_tasks(tasks):
    if not isinstance(tasks, list):
        err("tasks.json must contain a JSON array")
        return
    if len(tasks) != 10:
        err("expected exactly 10 tasks, found {}".format(len(tasks)))

    seen_ids = set()
    role_counts = Counter()
    for index, task in enumerate(tasks):
        label = "task[{}]".format(index)
        if not isinstance(task, dict):
            err("{} is not an object".format(label))
            continue
        if "task_id" in task and is_nonempty_str(task["task_id"]):
            label = "task '{}'".format(task["task_id"])
        check_required(task, TASK_REQUIRED, label)

        task_id = task.get("task_id")
        if is_nonempty_str(task_id):
            if task_id in seen_ids:
                err("duplicate task_id '{}'".format(task_id))
            seen_ids.add(task_id)

        if task.get("dashboard") != DASHBOARD:
            err("{} dashboard must be '{}'".format(label, DASHBOARD))

        role = task.get("role")
        if role not in ALLOWED_ROLES:
            err("{} has invalid role '{}'".format(label, role))
        else:
            role_counts[role] += 1

        outcome = task.get("expected_outcome")
        if not isinstance(outcome, dict):
            err("{} expected_outcome must be an object".format(label))
        else:
            outcome_type = outcome.get("type")
            if outcome_type not in OUTCOME_TYPES:
                err("{} has invalid outcome type '{}'".format(label, outcome_type))
            value = outcome.get("value")
            if outcome_type == "text" and isinstance(value, dict):
                value = value.get("text")  # {"text": ..., "regex": true} form
            if not is_nonempty_str(value):
                err("{} expected_outcome.value must be a non-empty string".format(label))

        if task.get("max_steps") != 35:
            err("{} max_steps must be 35, found {!r}".format(label, task.get("max_steps")))

    for role in ("patient", "doctor"):
        if role_counts[role] != 5:
            err("expected 5 '{}' tasks, found {}".format(role, role_counts[role]))


def main():
    issues = load_json(ISSUES_PATH)
    clean_screens = load_json(CLEAN_PATH)
    tasks = load_json(TASKS_PATH)

    issue_ids = set()
    if issues is not None:
        issue_ids = validate_issues(issues) or set()
    if clean_screens is not None:
        validate_clean(clean_screens, issue_ids)
    if issues is not None and clean_screens is not None:
        validate_cross_links(issues, clean_screens)
    if tasks is not None:
        validate_tasks(tasks)

    print("RoleLens Dashboard A planted-issue dataset validation")
    print("  worktree root : {}".format(WORKTREE_ROOT))
    if isinstance(issues, list):
        role_counts = Counter(i.get("role") for i in issues if isinstance(i, dict))
        type_counts = Counter(i.get("type") for i in issues if isinstance(i, dict))
        print("  issues        : {}".format(len(issues)))
        print("  by role       : patient={}, doctor={}".format(
            role_counts.get("patient", 0), role_counts.get("doctor", 0)))
        print("  by type       : " + ", ".join(
            "{}={}".format(name, type_counts[name]) for name in sorted(type_counts)))
    if isinstance(clean_screens, list):
        print("  clean screens : {}".format(len(clean_screens)))
    if isinstance(tasks, list):
        task_roles = Counter(t.get("role") for t in tasks if isinstance(t, dict))
        print("  tasks         : {} (patient={}, doctor={})".format(
            len(tasks), task_roles.get("patient", 0), task_roles.get("doctor", 0)))

    if errors:
        print("\nFAILED ({} error(s)):".format(len(errors)))
        for message in errors:
            print("  - {}".format(message))
        return 1

    print("\nOK: all checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
