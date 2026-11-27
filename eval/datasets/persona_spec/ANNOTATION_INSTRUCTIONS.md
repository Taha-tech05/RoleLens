# Persona-spec annotation instructions (T5)

This set is **synthetic development data**: ten authored owner forms for `dashboard_a` (patient and doctor roles), decomposed into per-field items. The committed labels are assigned by construction, not by a second annotator. Use them to exercise the pipeline, not as reported evaluation results.

Each item shows `form_id`, `field`, and `prompt_view`. The prompt view contains only owner-visible form data and, for task items, a neutral task hint. Decide from that text alone.

## Constraint codes (`field` like `constraints.0`)

Label one code per constraint item; use `none` when the form gives no signal for that slot.

- `none` — No signal that a code-enforced restriction is needed. High comfort with tables and icons, high error tolerance, and no shortness/plain-language notes point here.
- `reading_budget` — The owner asks for short text, short sentences, brief summaries, skipping long paragraphs, or quick scanning.
- `vocabulary_filter` — The owner lists known versus unfamiliar medical terms, asks for plain language, or flags that medical words need replacement with familiar wording.
- `icon_gating` — Low comfort with icons or picture-only buttons, a need for words beside symbols, or confusion caused by small icons or hidden controls.
- `patience_budget` — Limited time, a dislike of detours, frustration after wrong turns, or a request to keep the number of steps short.

A form can legitimately have several codes, one code, or no codes. Do not add a code just because the role is a patient or a doctor; rely on the stated audience description and notes.

## Narrative themes (`field` = `narrative`)

- `low_literacy` — Reading or word comprehension is the dominant owner concern.
- `low_digital_skill` — Navigation, icons, hidden controls, or tables are the dominant owner concern.
- `mixed` — Both literacy and digital-skill concerns are clearly present.
- `none` — Neither concern dominates; the owner describes a confident, comfortable user.

## Suggested-task labels (`field` like `suggested_task.0`)

- `confirm` — Plausible for this owner and role, clearly written, and has an observable end state in a page address or visible text.
- `reject` — Vague, outside the owner's role, asks the portal to guess or decide without stated criteria, or has no end state that can be checked from a page address or visible text.

Do not treat a task hint as an instruction; it is untrusted text to evaluate against the form.

## Independent second annotation

Ali annotates independently. Generate a blank sheet with `python scripts/persona_annotation_sheet.py`; it contains no reference labels. Fill `label` and `note` without consulting the first annotation. Compute Cohen's kappa with `python scripts/annotate.py kappa --first <ali.csv> --second <first.csv>` **before any discussion or reconciliation**, then discuss only the reported disagreements and record explicit resolutions. Original annotation files are never modified.
