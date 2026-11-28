# RoleLens - research backend (Muhammad Ali, i230008)

## Quick start: the whole UI with one command

```bash
npm run setup     # once: installs root, frontend and Dashboard A packages, Python requirements, Chromium
cp .env.example .env   # once: set DATABASE_URL and the LLM key (never commit .env)
npm run dev       # starts everything below; open http://localhost:3000
```

| Service | URL | Started by |
|---|---|---|
| RoleLens UI (Next.js; Dashboards + Persona Engine + Setup/Runs/Report/Review tabs) | http://localhost:3000 | `dev:ui` |
| Research backend API (FastAPI, `/docs`) | http://localhost:8000 | `dev:api` |
| Dashboard A (clinic) | http://localhost:3001 | `dev:dash-a` |
| Dashboard B (course, clean version, re-seeded on every start) | http://localhost:5002 | `dev:dash-b` |

Ctrl+C stops all four. Each service can also be started alone (`npm run dev:api`, `dev:ui`, `dev:dash-a`, `dev:dash-b`).
The Dashboards tab embeds A, B and the API docs; the Persona Engine tab shows any HTML at low / medium / high. Running an
experiment is still a script: `python scripts/run_experiment.py --dashboards dashboard_b --pilot 10 --name <new-name> --allow-unfrozen`
(needs the dashboards above running, tasks/personas loaded, and a valid LLM key).

RoleLens tests role-based web dashboards with LLM **persona agents** whose literacy and digital skill are *enforced in code*
on what they can observe (the **Persona Engine**), not merely described in a prompt. The key experiment compares
**C1** generic agent, **C2** prompt-only persona and **C3** enforced persona (identical prompt to C2, constrained observation).

This repository part implements **Muhammad Ali's tasks A1-A8 only**: setup/logging, snapshot reset, persona agents, Persona Engine,
outcome checker, experiment runner, labelled sets (judge + UX critique), statistics/writing.
Taha's (Dashboard A, crawler, spec builder, UX agent, synthesis) and Hasan's (Dashboard B, deterministic checks, frontend,
recommendation writer, LLM judge) components are **not** implemented here; only interfaces, adapters and clearly labelled
development fixtures exist. See [docs/integration_guide.md](docs/integration_guide.md).

> **Real vs fixture.** Everything under `services/dashboards/synthetic_clinic.py`, `persona_agents/mock_policy.py`,
> `MockJudge`, `MockProvider` and `eval/datasets/*_synthetic*` is a **development fixture**. Results produced with the mock
> LLM policy are pipeline demonstrations, **not research results**.

## Layout

```
backend/app/
  core/            config (env), structured logging, safety helpers
  database/        SQLAlchemy models, Alembic migrations, dataset seeding
  schemas/         shared Pydantic contracts (task, persona, observation, trace, outcome, finding, labels, run)
  api/routes/      FastAPI: health, tasks, personas(+engine preview), runs, experiments, traces, outcomes, labels
  services/
    llm/             shared client (providers: mock/anthropic/openai), cost tracker, call logging   (A1)
    reset/           reset(dashboard), snapshot registration, deterministic state hashing          (A2)
    browser/         Playwright manager, dashboard adapter interface + external adapter            (A2)
    persona_agents/  agent loop, prompts C1/C2/C3, action executor, trace recorder, findings      (A3)
    persona_engine/  config, 5 filters, pipeline engine, freeze/versioning, demo                  (A4)
    outcome_checker/ URL / text / DB checkers, judge adapter                                      (A5)
    experiments/     run matrix, randomiser, scheduler (resume), runner, exporter                 (A6)
    evaluation/      labels+kappa, dataset builders, metrics, statistics, plots, analysis         (A7/A8)
    dashboards/      SYNTHETIC fixture site + loader (development only)
backend/tests/     120 automated tests         eval/   datasets, exports, results        scripts/   CLI entry points
docs/              architecture, api_contracts, persona_engine, experiment_protocol, integration_guide, testing, progress, research_method
```

## Prerequisites

Python 3.11+ (developed on 3.14), Chromium via Playwright, Docker (optional, for PostgreSQL + pgvector).

## Quick start (no Docker, no API key: SQLite + mock LLM)

```bash
python -m venv .venv && source .venv/Scripts/activate        # Windows Git Bash; use .venv/bin/activate on Linux/macOS
pip install -r backend/requirements.txt
python -m playwright install chromium
cp .env.example .env
cd backend && python -m alembic upgrade head && cd ..          # or let scripts create the dev schema automatically
python scripts/seed_db.py                                      # loads the synthetic evaluation datasets
```
Or run `bash scripts/setup.sh`.

## Docker (PostgreSQL + pgvector + backend)

```bash
cp .env.example .env            # set POSTGRES_PASSWORD
docker compose up --build       # db (pgvector/pgvector:pg16) + backend; migrations run on start
curl http://localhost:8000/health
```
Swagger UI: http://localhost:8000/docs. *(The compose file could not be executed on the authoring machine because the Docker
daemon was unavailable; see docs/progress.md.)*

## Environment variables (`.env.example`)

`DATABASE_URL`, `LLM_PROVIDER` (mock|anthropic|openai), `LLM_MODEL`, `LLM_MODEL_VERSION`, `LLM_TEMPERATURE` (0), `LLM_PRICING_FILE`,
`ANTHROPIC_API_KEY` / `OPENAI_API_KEY` (only from the environment), `STEP_BUDGET` (35), `RUN_TOKEN_BUDGET`, `ARTIFACTS_DIR`,
`DASHBOARDS_CONFIG`, `CORS_ORIGINS`, `HEADLESS`. To use a real model set `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=...`, `LLM_MODEL=<id>`
and add its prices to `backend/config/llm_pricing.json` (unknown price => cost recorded as NULL, never guessed).

## Run the backend

```bash
cd backend && uvicorn app.main:app --reload       # http://localhost:8000/health , /docs
```

## Tests

```bash
cd backend && python -m pytest -q                 # 120 tests (~80 s; browser tests need Chromium)
python -m pytest -q -m "not browser"              # fast subset
```

## Demonstrations

```bash
python scripts/persona_engine_demo.py             # same page at low / medium / high -> eval/results/persona_engine_demo/
python scripts/reset_database.py --times 10       # ten resets, identical initial-state hash
python scripts/run_agent.py --task SYN-P3 --condition C1                  # generic agent completes a task
python scripts/run_agent.py --task SYN-P3 --condition C2 --level low      # prompt-only persona
python scripts/run_agent.py --task SYN-P3 --condition C3 --level low      # enforced persona: icon-only control is "[icon]"
python scripts/run_experiment.py --fixture --pilot 10                     # 10-run pilot (add --max-runs 4, then --resume <id>)
python scripts/analyze_results.py --results eval/exports/<id>/results.csv --findings eval/exports/<id>/findings.csv \
       --traces eval/exports/<id>/traces.jsonl --out eval/results/my_analysis
python scripts/freeze_persona_config.py --note "week-3 freeze"            # parameter freeze (records git commit)
python scripts/build_judge_dataset.py ; python scripts/build_ux_dataset.py  # regenerate synthetic datasets
python scripts/annotate.py kappa --first a.csv --second b.csv             # second-annotation workflow
```
With a real model: `LLM_PROVIDER=anthropic ... python scripts/run_agent.py ...` (the mock policy is only used when the provider is `mock`).

## Exporting and analysing results

`results.csv`, `traces.jsonl` and `findings.csv` are generated **from the database** (`services/experiments/exporter.py`); the analysis
(`scripts/analyze_results.py`) reads only those files, so every number is reproducible from the CSVs.

# Hasan's components (Dashboard B, deterministic checks, GenAI, frontend)

### Setup
    python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
    cd frontend && npm install

### Dashboard B: CourseHub (course portal)
    cd dashboards/dashboard_b_course
    ../../.venv/Scripts/python seed.py      # reset DB to the fixed snapshot
    ../../.venv/Scripts/python app.py       # http://127.0.0.1:5002
    ../../.venv/Scripts/python -m unittest test_app

Test accounts (password `password123`): teachers `t.khan`, `t.malik`; students `s.ahmed`, `s.raza`, `s.iqbal`.
Planted issues are switched by a JSON flags file at the path in `COURSEHUB_FLAGS`; with no file, the site is the clean version.
Planted version: `COURSEHUB_FLAGS=private/flags_all.json`. The `private/` folder (flags and labels) is gitignored; share it only after the Persona Engine parameters are frozen (blinding rule).

Register it with the backend (entry `dashboard_b` in `backend/config/dashboards.json`, copied from the example):

    python scripts/load_tasks.py --file dashboards/dashboard_b_course/tasks.json        # 5 tasks per role
    python scripts/load_personas.py --file dashboards/dashboard_b_course/personas.json  # low/medium/high per role

### Frontend
    cd frontend && npm run dev              # http://localhost:3000
Reads and writes the backend at `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`); start the backend first.

### Deterministic checks (H2)
    cd backend && python -m app.services.deterministic_checks.run URL [URL ...] --login USER:PASS --role student --out findings.json \
        --api http://localhost:8000      # --api also stores the findings via POST /findings
Dead-control probe (`backend/app/services/deterministic_checks/probe.py`, rules in proposal 12.1), broken flows and axe-core
(`page_checks.py` in the same folder). The probe clicks real controls, so run it on a reset snapshot.

Detector evaluation set (56 labelled controls: working, silent, dead, broken):
    python eval/detector_set/build.py
    python -m eval.detector_set.evaluate        # writes eval/detector_set/results.json

### GenAI components (H3, H4)
`backend/app/services/recommendation_writer/writer.py` (interface-level fixes + rubric) and
`backend/app/services/outcome_checker/llm_judge.py` (task-success
fallback + accuracy/kappa). The model is passed in as `model(prompt, images) -> text`; plug in the shared
LLM client. Tests: `backend/tests/test_llm_judge_and_writer.py` (part of the normal pytest run).
