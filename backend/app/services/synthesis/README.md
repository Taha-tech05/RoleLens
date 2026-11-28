# Deterministic Synthesis

This package implements T7: source tagging, cross-run deduplication, severity
scoring, grouping, and ranking for RoleLens findings. It is pure standard
library and fully deterministic: no LLM calls, no randomness, and no wall-clock
values appear in any output.

## Invariants

- **Source separation is absolute.** Findings are only ever merged when both
  `fingerprint` and `source` match. An agent finding and a detector finding with
  identical fields remain two separate findings, each preserving its `source`.
- **Deduplication is cross-run only.** Duplicates are the same issue observed in
  different runs. The merged finding keeps every contributing `run_id` in a
  sorted, unique `run_ids` list.
- **Agent-found is reported separately.** `SynthesisResult.agent_found_count`
  counts only `source == "agent"`. `detector_found_count` counts `axe` plus
  `detector`. `ux_agent` is counted only in `source_breakdown`.
- **Deterministic ordering.** Every collection is sorted by explicit keys, so
  the same input (in any order) yields the same output.

## Fingerprint

`make_fingerprint(role, task_id, page, element, issue_type)` normalizes each part
by lowercasing, stripping, collapsing whitespace, slugging non-alphanumeric
characters to `-`, then joining with `|`:

```
doctor|task-1|home-page|book-now|dead-control
```

The fingerprint deliberately excludes `source` and `run_id`, which are the axes
of the research comparison. `apply_fingerprints` fills only missing fingerprints.

Without an `issue_type`, the last part is a digest of the evidence (its `description` if present), so
different problems on one element stay separate. Reworded evidence then does not merge: producers should set
`issue_type`. `from_schema` also reads it from dict evidence, as written by the persona agents.

## Deduplication rule

1. Sort findings by `(fingerprint, source, run_id, finding_id)`.
2. Group by `(fingerprint, source)`.
3. For each group, keep the member with the highest
   `(severity_rank, impact)`; ties go to the earliest member in sorted order.
4. Merge all `run_id` values (plus any existing `run_ids`) into a sorted unique
   list on the representative.
5. Sort the representatives by `(fingerprint, source, run_id, finding_id)`.

## Severity formula

```
score = impact * 2 + frequency + (3 if role_blocking else 0)
```

When a finding has no severity and lacks `impact` or `frequency`, the pipeline derives the missing values:
impact by issue type (`abandon` 3; `failed`, `backtrack`, `reported` 2; `confusion` 1), otherwise 2;
frequency is the number of runs showing the issue after dedup, capped at 3. It is a run count, not a rate,
so compare severities only between sets with similar run counts. A supplied severity is never changed unless
both `impact` and `frequency` are given.

`impact` and `frequency` must be integers in `1..3` (otherwise `ValueError`).

| score | severity |
|-------|----------|
| <= 4  | low      |
| <= 7  | medium   |
| <= 9  | high     |
| > 9   | critical |

`severity_rank` maps `low=0`, `medium=1`, `high=2`, `critical=3` (unknown values
return `-1`) for descending sort order.

## Usage

```python
from synthesis.models import Finding
from synthesis.pipeline import synthesize

findings = [
    Finding(
        finding_id="f1",
        run_id="run-1",
        source="agent",
        category="usability",
        severity="",
        role="doctor",
        task_id="book-appointment",
        page="/appointments",
        element="button#book",
        evidence="Button does nothing",
        issue_type="dead-control",
        impact=3,
        frequency=2,
        role_blocking=True,
    ),
]

result = synthesize(findings)
print(result.findings[0].severity)          # critical
print(result.groups.keys())                  # usability, accessibility, functional
print(result.agent_found_count)              # 1
print(result.detector_found_count)           # 0
```

## Tests

From the worktree root:

```
python -m pytest backend/app/services/synthesis/tests -q
```
