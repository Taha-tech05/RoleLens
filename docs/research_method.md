# Research writing drafts (A8) - Muhammad Ali

> Status: **Method** and **Research Question** are final drafts. **Results** is a TEMPLATE: no real experiment has been run, and no number below is a result.

---
## Research Question (Proposal v2, Section 4 framing)

Under identical tasks, interface states, model and budgets, do persona agents with *enforced* literacy and digital-skill constraints find more of the planted
role-specific usability problems than (a) a generic agent and (b) the same persona given only as prompt text, without increasing false reports?

* **H1.** Enforced-persona agents have higher recall on planted comprehension and discoverability problems than both baselines, at similar precision.
* **H2 (manipulation check).** Low-level persona agents fail or abandon on planted jargon, icon-only and hidden-control problems where high-level agents succeed, while both behave alike on control (clean) screens.

The **C2 vs C3** comparison is the central one: the two conditions use *identical prompt text* and differ only in whether the observation passes through the Persona Engine, so any difference
is attributable to enforcement rather than to a better prompt. C1 vs C2 shows what prompt text alone changes; C1 vs C3 the total effect. A null or unexpected result is a valid outcome and will be reported as such.

---
## Method

**Design.** 2 dashboards x 2 roles x 5 tasks (20 task combinations). C1 (generic) runs once per task; C2 (prompt-only persona) and C3 (enforced persona) run at low and high
level; each configuration is repeated three times (about 300 runs). Run order is a seeded random shuffle (seed stored), so the list is reconstructable and conditions are interleaved.

**Agents.** One fixed API model (version pinned), temperature 0, step budget 35, identical token budget. At each step the agent receives the task, (C2/C3) the persona text, a short action history and an
*observation*, and replies with one JSON action validated against a fixed action space (click, type, select, hover, back, finish, give_up, report_issue). Invalid output is retried once and then recorded and the run stops;
invalid actions are never executed. Elements are addressed by ids issued in the latest observation, never by selectors. Page text is wrapped as untrusted data.

**Conditions.** C1: task + tools only. C2: C1 + role, literacy, digital skill, narrative, constraints; normal observation. C3: byte-identical prompt to C2; observation passes through the Persona Engine.

**Persona Engine.** A deterministic, code-level pipeline between browser and agent: (1) reading budget (headings/labels preserved; ~15 / ~40 words per text block for low / medium; full for high),
(2) icon-only and hover-only control gating by digital skill (`[icon]`, removed hover menus; tooltips after hover for medium), (3) vocabulary filter (words outside a public top-N frequency list or in a
domain-jargon list become `[unfamiliar word]`), (4) error-message filter (technical codes masked), (5) patience budget (back-tracks and steps; exhaustion forces `give_up("too confusing")`).
The engine edits only the agent's copy; the real DOM is unchanged. All thresholds are experimental starting values, not facts about real people; they are frozen before the experiment (version, hash and git commit recorded)
and probed with a one-step-lower/higher sensitivity configuration.

**Snapshot reset.** Before every run the dashboard's approved seed snapshot is restored, server sessions/caches cleared and a fresh browser context created. A hash over key tables and the normalised first-page DOM
is stored with the run; ten consecutive resets must produce an identical hash.

**Task outcomes.** Success is decided from the final state - URL match, expected text on the page, or an approved read-only database query returning a row - so any valid path counts. Outcomes that cannot be checked
in code use an LLM judge and are flagged `judge_based`.

**Data collection.** Every model call (model, version, tokens, cost, latency), every trace step (observation, reasoning, action, screenshot with outlined target, validation) and each run's outcome, cost and latency are stored in PostgreSQL;
`results.csv`, `traces.jsonl` and `findings.csv` are exported from the database.

**Metrics.** Recall on planted problems, precision (from reviewers' valid / false-positive labels) and false-alarm rate on matched clean screens - counting **agent-found findings only** (a finding needs a trace step showing an effect:
failure, abandonment, back-tracking or an explicit report). Axe-core / detector / UX-agent findings are reported separately and never merged. Behaviour: task success, steps, back-tracks, abandonment, efficiency (steps / shortest valid
path from the crawler's navigation graph; unavailable without it), cost and latency per run.

**Statistics.** Mean +- SD over the three repetitions per task cell and per grouping (condition, dashboard, role, task, literacy, digital skill). Paired Wilcoxon signed-rank tests for C1 vs C2, C1 vs C3 and C2 vs C3: per task
(pairs = repetitions; very low power, reported with its limitation) and across tasks (pairs = task means, primary). Tests that the data cannot support (too few pairs, all-zero differences) are reported as not computable, not forced.
H2 compares low and high on jargon, icon-only, hidden-control issues and clean screens (Fisher exact on exposure-level effect rates) plus a run-level manipulation check.

**Validity.** The Persona Engine author is blind to planted-issue lists until the parameter freeze; the jargon list mixes planted and non-planted terms; synthetic data only; fixed action space; owned test sites only.

---
## Results (TEMPLATE - to be filled from `scripts/analyze_results.py` output)

Fill after the real experiment; every number must be copied from `eval/results/<run>/table_*.csv` and `analysis_summary.json`.

| Item | Source file | Status |
|---|---|---|
| Task success, steps, back-tracks, abandonment, cost, latency by condition (mean +- SD) | `table_mean_sd_by_condition.csv` | pending real data |
| Per dashboard / role / task / literacy / digital-skill breakdowns | `table_mean_sd_by_*.csv` | pending |
| C1 vs C2, C1 vs C3, **C2 vs C3**: statistic, p, n pairs, direction, limitation | `table_paired_wilcoxon.csv` | pending |
| Recall, precision, false-alarm rate (agent findings only) | `table_recall.csv`, `table_precision.csv`, `table_false_alarm.csv` | needs planted + review labels (post-freeze) |
| H2: low vs high by issue group and on clean screens | `table_h2_by_issue_group.csv`, `table_h2_run_level.csv` | pending |
| Efficiency | `table_mean_sd_*` (efficiency columns) | needs navigation graph |
| Sensitivity (lower/higher config) | repeat the pipeline with `sensitivity_config` | pending |
| Plots 1-7 | `plots/*.png` | generated; recall/precision/false-alarm plots appear only when labels exist |

Interpretation guide (do not pre-write conclusions): report whether C3 > C2 on recall *and* whether precision/false alarms stayed similar; whether low differs from high on jargon/icon/hidden issues but not on clean
screens; and state null results plainly. Limitations to include: starting-value parameters, two synthetic dashboards, one model, 3 repetitions (low per-task power), judge-based outcomes, hover detection scope.

The development analysis in `eval/results/dev_fixture_analysis/` was produced with a **mock** policy on a **synthetic** site and demonstrates the pipeline only.
