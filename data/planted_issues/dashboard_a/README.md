# Dashboard A — PRIVATE Planted-Issue Dataset

> **PRIVATE / BLINDED.** This dataset is deliberately hidden from **Ali** (Persona Engine
> owner) until the Persona Engine parameters are frozen. Do **not** share, push, or surface
> it in Persona Engine work. **Reviewer for this work: Hasan** — never Ali.

This directory holds the labelled planted issues and matched clean controls for
RoleLens Dashboard A (clinic portal), plus the 10 task definitions used by the experiment
runner. It is the `T2` deliverable (`docs/pending.md`), isolated on branch
`feat/t2-dashboard-a-planted-issues`.

## Baseline vs injection

- **Dashboard A (T1) is intentionally clean** and ships a correct baseline today.
- The defects described here are **not** present in the code; they are introduced later in
  **T2a** per `injection_plan.md`. This dataset task modifies **no** UI code.
- Every planted issue has a matched clean control: the same screen and element without the
  defect, used as a negative to measure false positives.

## File inventory

| File | Purpose |
|---|---|
| `planted_issues.json` | 30 planted issues (frozen label contract: `issue_id, dashboard, role, page, element, type, flag_name, expected_effect, target_component, clean_counterpart_id`). |
| `clean_screens.json` | 30 clean controls, one matched to every issue (`clean_id, page, element, description, matched_issue_id`). |
| `tasks.json` | 10 tasks (5 patient + 5 doctor) following the frozen Task contract; `max_steps = 35`. |
| `injection_plan.md` | Per-issue mapping to `target_component` with how to inject the defect and how to preserve the matched clean control (T2a follow-up). |
| `README.md` | This file. |
| `validate.py` | Stdlib-only validator for the whole dataset. |

## Counts

- **Issues:** 30 total — **15 patient / 15 doctor**.
- **Clean screens:** 30 (1:1 with issues).
- **Tasks:** 10 — **5 patient / 5 doctor** (outcomes: 5 `url`, 3 `text`, 2 `db`).
- **Pages covered:** `/login`, `/patient`, `/patient/records`, `/patient/book`, `/doctor`,
  `/doctor/patients`, `/doctor/appointments` (all 7 allowed routes).

Per-role type spread (each role):

| type | flag_name | patient | doctor |
|---|---|---|---|
| medical_jargon | MEDICAL_JARGON | 2 | 2 |
| icon_only_button | ICON_ONLY_BUTTON | 2 | 2 |
| hidden_menu | HIDDEN_CONTROL | 1 | 1 |
| hover_only_menu | HOVER_ONLY_MENU | 1 | 1 |
| dead_button | DEAD_CONTROL | 2 | 2 |
| broken_flow | BROKEN_FLOW | 1 | 1 |
| ambiguous_label | AMBIGUOUS_LABEL | 2 | 2 |
| missing_feedback | MISSING_FEEDBACK | 2 | 2 |
| inconsistent_navigation | INCONSISTENT_NAV | 2 | 2 |
| **total** | | **15** | **15** |

## Run the validator

From the worktree root:

```bash
python data/planted_issues/dashboard_a/validate.py
```

It must exit `0`. The validator is stdlib-only and checks: JSON parses; issue count ≥ 25
(and exactly 30); exactly 30 clean screens; unique issue/clean ids; every issue's
`clean_counterpart_id` exists and points back; every clean screen's `matched_issue_id`
exists; valid roles/pages/types/flag names; required fields non-empty; `type`↔`flag_name`
mapping; every `target_component` file exists in the worktree; and tasks (exactly 10,
5 per role, unique ids, outcome type in `{url,text,db}`, `max_steps == 35`).

## Assumptions

- `target_component` paths are relative to the worktree root and reference the existing
  T1 components; T2a will edit these same files.
- Task outcomes use Dashboard A seed data (`lib/data.ts`): e.g. diagnosis
  `Mild vitamin D deficiency`, record status `pending`, patient `Omar Khalid`, and
  `pat-001` having 3 records.
- `DA-PAT-04` expects a *new* `scheduled` `pat-001`/`doc-002` appointment; the seed only has
  a `completed` one, so the check is unambiguous after booking.
- Do not commit or merge this work without Hasan's review; do not involve Ali.
