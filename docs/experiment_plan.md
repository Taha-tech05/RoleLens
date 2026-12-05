# Experiment plan (fixed BEFORE the results were seen)

Written 2026-12-05, after the Persona Engine freeze (`primary-v1`, SHA-256 `4276b306…`, base commit `f61f850`) and before any
primary or comparison run. Any later change is recorded as a deviation at the end of this file.

## Research question and hypotheses
As in the proposal. **H1:** enforced-persona agents (C3) find more of the planted role-specific problems than C1 and than C2 at similar precision.
**H2 (manipulation check):** low-level agents fail, abandon or back-track on jargon, icon-only and hidden-control barriers where high-level agents succeed,
and behave alike on clean screens. The key comparison is **C2 vs C3** (identical prompt; only the observation differs).

## Design
* Dashboard B (course portal, clean version, no planted-issue flags): 2 roles x 5 tasks = 10 tasks. Dashboard A is added when Taha's owner-confirmed personas exist.
* Configurations: C1, C2-low, C2-high, C3-low, C3-high. Controls: one model with a pinned id, temperature 0, step budget 35, token budget, reset before every run,
  persona text identical for C2 and C3, frozen Persona Engine parameters.
* **Stage 1, comparison of alternatives (rubric D3):** the same 50 runs (5 configurations x 10 tasks x 1 repetition, seed 1) for each candidate model:
  `deepseek/deepseek-v4.1-flash-1017`, `google/gemini-2.5-flash-lite`, `openai/gpt-oss-20b` (all cheap, pinned, via OpenRouter).
* **Stage 2, primary experiment (rubric E2/E3):** the selected model, 5 configurations x 10 tasks x **3 repetitions** = 150 runs (seed 2026).
  Reported as mean ± SD over the repetitions with paired Wilcoxon signed-rank tests (per task and across tasks).

## Model selection rule (applied mechanically by `scripts/run_primary_plan.py`)
1. Keep models whose first-reply validity (valid action on the first reply) is at least 85%; if none qualify, keep all.
2. Among those choose the highest task success of **C1** (a competent generic agent avoids floor effects that would hide persona effects).
3. Ties: higher success over all configurations, then lower cost per run.
The rule uses no result of the C2-vs-C3 comparison, so the choice cannot favour the hypothesis.

## Metrics
Task success (end state), steps, back-tracks, abandonment, cost, latency; tool-call success and first-reply validity; efficiency only with the navigation graph.
Recall, precision and false-alarm rate need the planted-issue and review labels (obtained only after the freeze) and are reported when those exist.

## Stopping and safety
Per-experiment spend cap (`EXPERIMENT_COST_CAP_USD`); step, token and cost caps per run; failed runs are retried twice, then reported (not dropped).
Infrastructure failures (rate limits, provider errors) are rerun; agent-level failures are kept as results.

## Deviations
(none yet)
