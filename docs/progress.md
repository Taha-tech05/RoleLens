# Progress (Muhammad Ali, A1-A8)

Legend: **Tested** = automated test passes (120 tests, see docs/testing.md). All tests use the synthetic fixture and the mock LLM.

## Completed AND tested
| Item | Evidence |
|---|---|
| A1 FastAPI app, /health, env config, structured logs, CORS, OpenAPI | test_infrastructure, test_api |
| A1 required tables + Alembic migration (SQLite run) | test_alembic_migration_creates_all_tables |
| A1 shared LLM client, mock provider, call logging (tokens source flagged, cost from config, latency, errors) | test_infrastructure |
| A2 reset(dashboard), state hashing, fresh context, session clear, **10 identical hashes** | test_reset (fixture dashboard only) |
| A3 agent loop, 8 validated actions, retry-once, 35-step cap, trace + screenshots (target outlined), report_issue attribution, C1/C2/C3, C2==C3 prompt | test_agent_conditions |
| A4 five filters, pipeline, leakage tests, sensitivity config, freeze/version/tamper detection, low-vs-high demo | test_persona_engine, `eval/results/persona_engine_demo/` |
| A5 URL/text/DB checkers, read-only SQL guard, judge adapter (mock + wrapper for Hasan's function) | test_outcome_checker |
| A6 300-run matrix, seeded shuffle, reset per run, resume after crash, retries, CSV/trace/findings export, 10-run pilot | test_runner, `scripts/run_experiment.py` (pilot ran) |
| A7 judge set (57 items: 18 success / 39 failure) and UX set (60: 30 violation / 30 none), schemas, quality validator, Cohen's kappa, annotation workflow | test_evaluation; files under `eval/datasets/` - **both SYNTHETIC** |
| A8 recall, precision, false-alarm, mean+-SD, paired Wilcoxon (per task and across tasks), H2 (run-level and by issue group), efficiency, plots, CSV-driven pipeline | test_evaluation; dev analysis in `eval/results/dev_fixture_analysis/` |

## Implemented but NOT tested against the real thing
* `docker-compose.yml`, `backend/Dockerfile` (Docker daemon unavailable here), PostgreSQL/pgvector (`CREATE EXTENSION vector` in the migration is untested).
* `AnthropicProvider`, `OpenAIProvider` (no API keys).
* `ExternalDashboardAdapter` (command reset, logins) - only config-validated; no real dashboard available.
* `HasanJudgeAdapter` with Hasan's real `judge_task` (tested with a stub of the same signature).
* The `POST /experiments/{id}/start` background endpoint.

## Blocked by teammate integration
Real Dashboard A (Taha) and B (Hasan) incl. seed/reset scripts, verification queries and logins; Taha's task API and confirmed persona specs; the unmarked domain-jargon list;
navigation graph (efficiency); Hasan's LLM judge; review labels (precision); second-annotation datasets (Taha's persona-spec set, Hasan's recommendation set) -
`scripts/annotate.py` is ready but no data exists, and **none was fabricated**.

## Pending real experiment data / timing
* **Parameter freeze (end of week 3)** not performed yet; then planted-issue labels may be loaded.
* Real-LLM pilot and the full ~300-run experiment on Dashboard A (week 5); recall/precision/false-alarm/H2-by-issue-group need planted + review labels.
* Real UX-critique set (screenshots from public demo dashboards, independent annotation) and real judge set (labelled agent run outcomes after the freeze) - the committed sets are synthetic stand-ins.
* Results section is a template until real data exists (docs/research_method.md).

## Known limitations
* Hover-only detection covers CSS `:hover` rules and marker attributes, not JS-only menus.
* Rare proper names are masked by the vocabulary filter at low level.
* Per-task Wilcoxon has only 3 pairs (min two-sided p = 0.25); the across-task test (n = tasks) is the primary one.
* Mock policy ignores persona text, so C2 == C1 in dev data: *that is an artefact of the mock, not a finding*.
