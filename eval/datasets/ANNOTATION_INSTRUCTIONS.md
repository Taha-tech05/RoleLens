# Annotation instructions

Datasets are versioned (`<name>_set_v<version>.json` + `.csv`) and carry `provenance`, `is_synthetic` and per-item source fields.
**The committed v0.1.0-synthetic sets are generated development data, not real evaluation data.** Replace them with real sets before reporting any judge / UX-agent metric.

## Judge set (labels: `success` | `failure`)
* Decide only from the **final-state evidence** (final URL, page text, database row) against the expected outcome. Never from `agent_claim` (what the agent said).
* A different valid path to the same end state is `success`. Include failed runs: wrong state, partial progress, no action.
* Real set: label real run outcomes **after the parameter freeze** using the end-state checks; record `evidence_source` (url | text | db).

## UX critique set (labels: `H1`..`H10` or `none`)
H1 Visibility of system status - H2 Match between system and real world - H3 User control and freedom - H4 Consistency and standards - H5 Error prevention -
H6 Recognition rather than recall - H7 Flexibility and efficiency of use - H8 Aesthetic and minimalist design - H9 Help users recognize, diagnose, recover from errors - H10 Help and documentation.
* One primary heuristic per screen; `none` when no violation is identified (keep clean screens, they are the negatives).
* Real set: screenshots of **other public demo dashboards** (not Dashboard A or B) so the annotator stays blind to the planted issues.

## Independent second annotation (Taha's persona-spec set, Hasan's recommendation set, and the sets above)
1. `python scripts/annotate.py template --dataset <file>.json --annotator <name> --out sheet.csv` (the sheet contains **no** labels).
2. Annotate `label` in the sheet without looking at the first annotator's file.
3. `python scripts/annotate.py kappa --first a.csv --second b.csv --out kappa.json` **before any discussion** -> n, agreement, Cohen's kappa, disagreement list. Originals are never modified.
4. Discuss only the listed disagreements, write `resolutions.csv` (item_id,label), then `annotate.py resolve ...` -> final labels.
Do not fabricate first-annotator labels for datasets that have not been provided.
