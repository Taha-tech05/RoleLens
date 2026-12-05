# Reproducibility package (rubric E5)

Everything reported in the paper can be regenerated from the stored runs with one command, and every output is hashed in a manifest.

## What is included
| Item | Where |
|---|---|
| Code (backend, agents, Persona Engine, runner, evaluation, UI, dashboards) | this repository; Docker images in `docker-compose.yml` |
| Configuration | `.env.example` (no secrets), `backend/config/llm_pricing.json`, Persona Engine parameters in `backend/app/services/persona_engine/config.py`, frozen version file written by `scripts/freeze_persona_config.py` |
| Data | synthetic dashboards A and B (`dashboards/`), tasks and personas (`dashboards/dashboard_b_course/*.json`, `data/`), evaluation sets (`eval/datasets/`) |
| Experiment logs | database tables `runs`, `trace_steps`, `llm_calls` (model, prompt hash/version, tokens, latency, cost, errors) exported to `docs/results/main/data/<experiment>/` (`results.csv`, `traces.jsonl`, `findings.csv`) |
| Main results table + figures | `docs/results/main/main_results_table.{md,csv}`, `analysis/` |
| Manifest | `docs/results/main/manifest.json`: code commit, package versions, models, prompt versions and hashes, persona-engine config hash, seeds, SHA-256 of every output |

## Regenerate the main results table
```bash
pip install -r backend/requirements.txt
cp .env.example .env              # DATABASE_URL pointing at the database that holds the runs
python scripts/reproduce_results.py                 # non-pilot experiments
python scripts/reproduce_results.py --experiment <experiment_id>
```
If the original database is not available, run the experiment again (the order is a seeded shuffle, so the run list is identical):
```bash
docker compose up --build -d
python scripts/run_experiment.py --dashboards dashboard_a dashboard_b --name primary --seed 2026 --persona-config primary-v1 --tasks-per-role 5
python scripts/reproduce_results.py
```
Statistics: mean ± SD over repetitions (`backend/app/services/evaluation/main_table.py`), paired Wilcoxon signed-rank tests per task and across tasks
(`statistics.py`), false-alarm / precision / recall need the planted and review labels (`--planted`, `--review`).

## Controls that make the runs comparable
Same model and version, temperature 0, step budget 35, token budget, tasks, persona text for C2 and C3, and a snapshot reset before every run
(initial-state hash stored per run). The agent prompt is versioned (`agent-prompt-v1`, hash logged per call) and a test fails if the prompt text changes without a version bump.

## Verification checks the evaluators can run
`python scripts/scan_secrets.py` (no secrets in files or history) · `cd backend && python -m pytest -q` · `python scripts/reproduce_results.py` ·
`GET /evaluation/summary` (live requirement checklist) · `python scripts/reset_database.py --dashboard dashboard_b --times 10` (identical start hashes).
