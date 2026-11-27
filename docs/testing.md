# Testing

`cd backend && python -m pytest -q` -> **120 passed** (about 80 s). Fast subset: `-m "not browser"`.

| File | Covers |
|---|---|
| test_infrastructure.py | /health, tables, Alembic migration, mock provider, call logging (provider vs estimated tokens, error logging) |
| test_persona_engine.py | each filter (reading, vocabulary, controls, errors, patience), pipeline determinism, **leakage** (secrets never in the observation), engine does not modify the DOM, hover behaviour, sensitivity config, freeze/immutability/tamper detection, live low-vs-high difference |
| test_reset.py | **10 consecutive resets -> identical hash**, fresh context each time, cookie/localStorage isolation, snapshot restoration, session clearing, hash stored on the run, DOM normalisation |
| test_agent_conditions.py | end-to-end agent (trace + screenshots + outlined target), C1 prompt has no persona, **C2 == C3 system prompt**, C3 observation constrained vs C2 normal, invalid output retried once, unseen/filtered id rejected, forced give_up, 35-step budget, report_issue tied to a step, no findings for a clean success, LLM calls logged |
| test_outcome_checker.py | URL modes, text, DB (success/failure, two valid paths, read-only enforcement, bound params), judge adapter (mock + Hasan wrapper), fail-closed behaviour |
| test_runner.py | 300-run matrix, seeded reproducible randomisation, idempotent experiment creation, frozen-config requirement, **10-run pilot**, reset before every run, CSV, **crash + resume without re-running completed runs**, retry/failure |
| test_evaluation.py | Cohen's kappa (known values), annotation workflow, dataset quality bars, mean+-SD, Wilcoxon vs SciPy + degenerate cases, precision/recall/false-alarm (**agent source only**), efficiency graph (ties), H2, plots, CSV-driven pipeline reproducibility |
| test_api.py | endpoint contracts, validation errors, path-traversal protection, engine preview |

## What the tests do NOT prove
* They run on the **synthetic fixture** with the **mock LLM policy**. They show the code works; they say nothing about real dashboards or real model behaviour.
* PostgreSQL/pgvector/Docker were not exercised (Docker daemon unavailable on the authoring machine); the Alembic migration was run on SQLite only.
* Anthropic/OpenAI providers were not called (no keys); `ExternalDashboardAdapter` and `HasanJudgeAdapter` were tested only with stubs.
