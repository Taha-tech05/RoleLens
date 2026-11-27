# Persona Engine (A4) - the research contribution

C2 *tells* the agent how the persona behaves. C3 *additionally enforces* the persona's limits on the **observation** the agent receives.
All parameters are **experimental starting values** (Proposal v2, Section 5), **not facts about real people**. A 15-word reading budget
is a modelling choice, not a claim about everyone with low literacy. They are fixed before the experiment, reported in full, and
probed by a sensitivity analysis.

## Pipeline (`engine.py`, order configurable in `config.pipeline_order`)

```
raw page -> extract (read-only JS) -> reading -> controls -> vocabulary -> errors -> patience -> ConstrainedObservation (+ forced give_up)
```
Deviation from the brief's listed order: **controls runs before vocabulary** because controls decides which strings (labels, revealed
tooltips) the agent may see, and the vocabulary filter must act on those final strings. `PersonaEngine` refuses the opposite order.

## Filters (each an independent, unit-tested function; all knobs in `config.py`)

| Filter | low | medium | high |
|---|---|---|---|
| Reading budget (`filters/reading_budget.py`) | 15 words / text block | 40 | full |
| Vocabulary (`filters/vocabulary.py`) | words outside the top-5000 English words (wordfreq) **or** in the domain-jargon list -> `[unfamiliar word]` | top-20000; jargon masked unless in the lay-terms list | none |
| Controls (`filters/controls.py`, digital skill) | icon-only -> `[icon]` (aria-label/title/tooltip dropped); hover-only menus removed; hover action is a no-op | `[icon]` until the element was hovered, then its tooltip/label appears; hover menus appear only after a real hover | normal accessible view |
| Errors (`filters/errors.py`) | technical codes/exception names/paths -> `[error text]`; stack lines removed; plain sentences kept | plain-language part only | full |
| Patience (`filters/patience.py`) | 2 back-tracks / 15 steps | 4 / 25 | 6 / 35 |

Rules that protect validity
* Headings, labels, status and error blocks are **exempt from truncation** (kept) so navigation anchors and outcome feedback survive.
  Truncation removes text only from the agent's copy. The real DOM is untouched and the outcome checker reads the real page/DB.
* Truncation is logged as counts (`engine_debug.truncated_blocks`) in the trace for researchers, **never** passed to the agent.
* Element identity: `href` is never exposed (a masked icon must not leak its destination). Hidden (not rendered) elements are never extracted.
* Hover-only detection: stylesheet rules `X:hover Y` (target Y after `:hover`) plus `data-hover-menu` / `data-hover-only` attributes. JS-only (mouseenter) menus are not detectable -
  a documented limitation; dashboards should expose hover menus through CSS or the marker attributes.
* The vocabulary filter has no access to planted-issue labels and no per-word tuning. Names that are rare English words are masked at low level (documented limitation).

## Patience definitions
step = executed action; backtrack = `back`, revisiting an earlier URL, or the N-th identical failed action in a row (N = `repeat_fail_threshold`);
exhausted when `steps >= max_steps` **or** `backtracks >= max_backtracks`. The engine then returns `forced_action = give_up("too confusing")`; the agent loop
executes it **without calling the model**, so it cannot be ignored. `max_steps = min(patience, 35)`: patience only stops runs earlier.

## Sensitivity configuration
`sensitivity_config(base, "lower"|"higher")` returns a *separate* config: numeric parameters scaled by 0.67 / 1.33; ordinal modes (tooltip, hover menu, error) shifted one step.
It never mutates the primary configuration.

## Freeze (`freeze.py`, `scripts/freeze_persona_config.py`)
`freeze_config` writes `config/persona_engine/<version>.frozen.json` (config, SHA-256, git commit, UTC timestamp) and a DB row. A frozen version cannot be overwritten
(`ConfigAlreadyFrozen`); loading verifies the hash (`ConfigTampered`). A genuine bug fix requires a **new** version (`new_version_from`). Each run stores the
version and (for C3) the full parameter set. The runner refuses a non-frozen config unless `allow_unfrozen_config=True` (pilot/dev only).
**The freeze is due at the end of week 3 and has NOT been performed yet** (the planted-issue lists are still blinded).

## Demo
`python scripts/persona_engine_demo.py` writes `eval/results/persona_engine_demo/` (page, screenshot, `observations.json/.md`): low and high clearly differ
(masked jargon, `[icon]`, removed hover menu, `[error text]`, truncation) and medium shows the tooltip only after hover.
