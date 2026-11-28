# Before/After Run Diff

This package implements T8: comparing two runs of the same dashboard and
splitting findings into **resolved**, **still present**, and **new**. It is pure
standard library and fully deterministic — no LLM calls, no randomness, and no
wall-clock values appear in any output.

## Contract

- **Grouping key is `fingerprint`.** When a finding's `fingerprint` is empty,
  it is computed with `synthesis.fingerprint.make_fingerprint` from
  `(role, task_id, page, element, issue_type)`. Explicit fingerprints are
  preserved as-is.
- **Classification:**
  - fingerprint present only in `before` → `resolved`
  - fingerprint present only in `after` → `new`
  - fingerprint present in both → `still_present`
- **One entry per fingerprint.** Duplicates within a run collapse into a single
  `DiffEntry`; all contributing `run_id` values (including existing `run_ids`)
  are merged into a sorted, unique list.
- **Deterministic representatives.** Each entry keeps the representative
  finding with the lowest `(finding_id, source)`.
- **Source tags are never merged.** `DiffEntry.by_source` holds one
  representative per source (agent, ux_agent, axe, detector), and
  `DiffEntry.sources` lists them sorted. An agent finding and a detector finding
  with the same fingerprint share an entry but remain separate source records —
  nothing is relabelled or collapsed into one source.
- **Stable ordering.** Every list is sorted, so the same input in any order
  yields the same result.
- **Inputs are not mutated.** Works with `Finding` instances or any objects that
  expose the same attributes.

## Result shape

```python
RunDiff(
    resolved=[DiffEntry, ...],
    still_present=[DiffEntry, ...],
    new=[DiffEntry, ...],
    counts={
        "resolved": int,
        "still_present": int,
        "new": int,
        "total": int,
    },
)
```

`DiffEntry` holds:

| field | meaning |
|-------|---------|
| `fingerprint` | grouping key |
| `finding` | overall representative finding |
| `by_source` | `{source: representative finding}` |
| `sources` | sorted unique source tags |
| `run_ids` | sorted unique run IDs |

`RunDiff` and `DiffEntry` both expose `as_dict()` / `to_dict()` returning plain
JSON-serializable data, plus `RunDiff.from_dict()` / `DiffEntry.from_dict()` for
round-tripping.

## Usage

```python
from report_diff import diff_runs

result = diff_runs(before_findings, after_findings)

print(result.counts)
# {'resolved': 2, 'still_present': 5, 'new': 1, 'total': 8}

for entry in result.new:
    print(entry.fingerprint, entry.sources, entry.run_ids)

payload = result.as_dict()   # JSON-ready
```

## Tests

From the `backend/` directory:

```
python -m pytest app/services/report_diff/tests -q
```
