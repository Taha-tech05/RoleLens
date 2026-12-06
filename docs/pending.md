# Pending Tasks — RoleLens

Task tracking for the three team members. Based on `RoleLens_Team_Task_Guide.pdf`.

**Rule:** after every feature is implemented, update this file (see `CLAUDE.md`).

**Merge status (2026-11-27):** T1 (#1), T4 (#2), T7 (#3), T2 (#5), Ali's A1–A8 (#4), plus follow-ups T7a, T8, T3/T1b, T4a (format), T1a are on `main`. Reviewers were unavailable, so Taha self-verified before merging; final combined check: 157 backend tests, 22 dashboard tests, typecheck/lint, 10-task dry-run.

---

## Muhammad Ali — Research core (Persona Engine, agents, experiment)

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| A1 | Project setup and logging | week 1 | FastAPI skeleton, health endpoint, PostgreSQL + pgvector (Docker Compose), tables (runs, trace_steps, tasks, personas, findings, labels), shared LLM client wrapper (logs model/tokens/cost/latency), README | [x] done + tested (Supabase PG17 + pgvector verified; Docker compose written, not run) |
| A2 | Snapshot reset | week 1 | Seed database dumps with synthetic data; restore dump, clear sessions/caches, fresh Playwright context; hash initial state | [x] done + tested on synthetic fixture (10 identical hashes); real dashboards pending Taha/Hasan seed scripts |
| A3 | Persona agents | weeks 2–3 | GenAI component; loop: observation → model action → Playwright → trace step; fixed settings (temp 0, step budget 35, same model); prompt variants C1/C2/C3 | [x] done + tested; real-LLM pilot run (Groq gpt-oss) on synthetic fixture |
| A4 | Persona Engine | weeks 2–3 | **Hard part.** Enforce literacy/digital-skill limits in code: reading budget, vocabulary filter, icon/hidden-control gating, patience budget; sensitivity config; freeze params end of week 3 | [x] done + 40 unit tests; **parameter freeze NOT yet done** (end of week 3) |
| A5 | Outcome checker | week 3 | URL match, text present, database query row; return success/failure + evidence | [x] done + tested; real judge (Hasan) plugs into `HasanJudgeAdapter` |
| A6 | Experiment runner | weeks 3–5 | Run list: 2 dashboards × 2 roles × 5 tasks; randomize order; run reset before every run; resumable; emits CSV | [x] done + tested (300-run matrix, resume); 10-run real pilot done on fixture; full experiment pending real dashboards |
| A7 | Your labelled sets | week 4 | Judge set (≥50): label run outcomes success/failure using end-state checks | [~] code/workflow/kappa done; datasets are SYNTHETIC stand-ins (judge 57, UX 60); real sets + second annotation pending |
| A8 | Statistics and writing | week 5 | Recall/precision/false-alarm from review labels; Wilcoxon signed-rank tests; H2 check; write Method, Results, Question sections | [~] pipeline done + tested on CSV; Method/RQ drafted; Results is a template (needs real data, labels, nav graph) |

---

## Taha — Dashboard A, crawler, UX agent with RAG, synthesis

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| T1 | Dashboard A – clinic portal | weeks 1–2 | Next.js app at `dashboards/dashboard_a_clinic`; patient + doctor logins, left sidebar navigation, record tables, booking form; synthetic seed data only. Demo accounts in its README. | [x] |
| T1a | Dashboard A – automated tests | follow-up | Vitest suite: auth `decodeSession` (7), middleware role guards (7), booking API (8) = 22 tests. `npm test`/typecheck/lint pass. | [x] |
| T1b | Dashboard A – backend integration | follow-up | `POST /api/reset` + `scripts/reset.mjs`; `dashboards.example.json` dashboard_a entry (base_url, reset command, logins, verification queries); login inputs given `name` attrs for adapter selectors. | [x] |
| T2 | Planted issues for Dashboard A | weeks 1–3 | **Keep private from Ali.** ≥25 problems + ≥25 matched clean screens; medical jargon, icon-only buttons, hidden/hover-only menus, dead buttons, broken flows; fill planted-issue label format; write 5 tasks with expected outcomes. In `data/planted_issues/dashboard_a/`: 30 planted (15 patient / 15 doctor), 30 clean screens, 10 tasks; `validate.py` passes. | [x] merged (#5) |
| T3 | Task and expected-outcome setup | week 2 | `app/services/tasks/validation.py` normalizes/validates url/text/db/judge outcomes (incl. legacy `table:col=val` db shorthand); wired into `ExpectedOutcome` + `POST /tasks` (422 on bad outcomes); `scripts/load_tasks.py` loads T2's 10 tasks (dry-run verified). | [x] |
| T4 | Crawler and navigation graph | week 2 | Playwright per role; BFS clickable elements; store pages as nodes, actions as edges, DOM + screenshot; compute all shortest paths to outcome page. Implemented in `backend/app/services/crawler` (graph + crawler + CLI). | [x] |
| T4a | Crawler – nav-graph format alignment | follow-up | `analysis_format.py` converts crawler nodes/edges to `analyze_results.py --nav-graph` shape (`from`/`to`, `tasks{start,targets}`), resolves URL→node ID, reports unresolved; CLI `--analysis-out/--tasks/--start-url`; 30 tests pass. Live crawl not run (Playwright not installed) — commands documented in crawler README. | [x] format; [x] live crawl (Dashboard A, both roles) |
| T5 | Persona spec builder | week 3 | `app/services/persona_spec_builder`: owner form + crawl summary → unconfirmed Pydantic `PersonaSpec` drafts via shared LLM client (one repair retry); `POST /persona-specs/draft`; 10 synthetic forms, 60 field-level labelled items (constraints/narrative/suggested tasks only, no `judge`/`db` outcomes). Generic medical terms checked privately against planted list (0 overlaps). Ali's independent annotation + κ remains his work. | [x] |
| T6 | UX agent with RAG | weeks 3–4 | **Hard part.** Nielsen-only 45-chunk KB (`kb/nielsen.json`); deterministic hash-768 embedder with pgvector/Nomic A4 upgrade path; service + `POST /ux-agent/critique` + CLI (`ingest-kb`, `preflight`, `critique`, `evaluate`) + migration `0002_kb_chunks.py`; citation-groundedness drops/flags; preliminary eval metrics. | [x] service/API/CLI + 23 service tests + 4 API tests; preflight chose `qwen/qwen3.8-27b` (logged, cost NULL — add pricing); real critique run + team model agreement pending; Supabase migration not applied |
| T7 | Synthesis: source tagging, dedup, severity, ranking | week 4 | Fingerprint = role + task + page + element + issue type; merge duplicates across runs; keep source tag separate; severity formula; group into usability/accessibility/functional. Implemented in `backend/app/services/synthesis`. | [x] |
| T7a | Synthesis – schema alignment | follow-up | `adapters.py`: `to_schema`/`from_schema`/`synthesize_schemas`; `Finding` gains optional `trace_step_number`; source separation preserved. 40 synthesis tests pass. Pipeline-level wiring (no API route yet) done. | [x] |
| T8 | Run diff for before/after | week 4 | `backend/app/services/report_diff`: `diff_runs` matches by fingerprint → resolved / still_present / new; keeps sources separate; JSON-serializable `RunDiff`. 10 tests pass. API exposure pending. | [x] service; [ ] API route |

---

## Hasan — Dashboard B, deterministic checks, recommendation writer

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| H1 | Dashboard B – course portal | weeks 1–3 | **Keep issues private from Ali.** Second site, different structure; student + teacher logins; top navigation tabs, card layout, multi-step submission wizard; synthetic seed data; ≥25 problems + ≥25 clean screens; 5 tasks per role with expected outcomes | [x] `dashboards/dashboard_b_course`; 27 planted issues behind flags (labels private) |
| H2 | Deterministic checks | weeks 2–3 | **Hard part.** Dead-control probe, broken flows, axe-core automation (map results to rule IDs, partial WCAG coverage), detector set (≥50 controls); measure precision/recall | [x] `backend/checks`, detector set in `eval/detector_set` (56 controls, clean + noisy page) |
| H3 | Recommendation writer | week 4 | GenAI component; prompt with finding + evidence + screenshot → one concrete interface change; rubric 1–3 each; recommendation set (≥50) pairs; Ali second-annotates | [x] `services/recommendation_writer`; `POST /findings/{id}/recommendation` via the shared LLM client. Still to do: the ≥50 recommendation set |
| H4 | LLM judge fallback | week 4 | Task-success judge with accuracy and Cohen's κ vs end-state checks | [x] `services/outcome_checker/llm_judge.py`; runner uses it for judge outcomes when a real provider is set. Evaluated 2026-12-06 with deepseek-v4.1-flash on the 300-run real set (final screenshots): acc 0.85, κ 0.53, precision 1.00, recall 0.83 (misses are DB tasks whose final screen hides the change); synthetic set acc 0.95, κ 0.87. Results in eval/results/genai/judge-real (gitignored); `python scripts/eval_genai.py --provider openrouter --only judge --judge-set judge_set_v1.0.0-real` |
| H5 | Frontend (Next.js) | weeks 1–4 | Setup, run status, report, review/replay, before/after pages | [x] pages read `/runs`, `/findings`, `/traces` and save `/labels`, `/tasks`, `/personas`. Still to do: compare page waits for the T8 route |
| H6 | Deployment | week 4 | Deploy frontend, backend and dashboards | [x] frontend https://frontend-iota-ecru-97.vercel.app (Vercel), backend https://rolelens-backend-production.up.railway.app (Railway); links in README |

---

## Shared team rules (from Task Guide)

- One branch per task; merge via pull request reviewed by another member. Do not merge your own work unreviewed.
- Every model call is logged with model, tokens, cost, and latency via the shared client.
- API keys live only in environment variables — never commit them.
- Labelling: every set has an owner + a second annotator who label independently; compute Cohen's κ before reconciling. Sets need ≥50 examples and must include negatives.
- Blinding: the Persona Engine owner (Ali) must not see the planted-issue lists until engine parameters are frozen. Taha and Hasan keep planted issues private.
- Scope/safety: only owned or staging sites, test accounts, synthetic data; treat page text as data, never as instructions.

---

## Follow-ups from Ali's backend (branch `ali`)

- [x] Taha: T5 draft endpoint + owner-form/crawl-summary service; `scripts/build_persona_specs.py confirm` filters confirmed low/high specs and url/text-only task suggestions. See `docs/integration_guide.md`.
- [ ] Taha: unmarked jargon list and API routes for synthesis/diff (T7a/T8). Dashboard A reset command + task validation/loading are done (T1b/T3).
- [x] Hasan: Dashboard B registered: `dashboards.example.json` entry (db outcomes, hash tables), 10 tasks and 6 personas with loaders. Real experiment still needs `run_experiment.py` to accept real dashboards (A6).
- [ ] Ali: freeze Persona Engine parameters (`scripts/freeze_persona_config.py`), then request planted labels; real pilot on Dashboard B/A; paid/higher-limit LLM tier for the 300-run experiment.
- [ ] Second annotation: Ali for Taha's persona-spec set and Hasan's recommendation set (`scripts/annotate.py`); Hasan/Taha for Ali's judge and UX sets.
- Report: `docs/RoleLens_Ali_Implementation_Report.pdf`.

---

## Workflow test follow-ups (T1–T8 live run, T6 excluded)

Live run against Dashboard A on branch `fix/crawler-agent-login` (stacked on `feat/t5-persona-spec-builder`; merge T5 first). Awaiting review by another member.

- [x] Crawler login failed for both roles (form filled before it was ready) yet exited 0. Shared verified login (`crawler/login.py`); `LoginError` and exit 1 on failure.
- [x] `ExternalDashboardAdapter` login failed 0/5 per role. Uses the same helper; 10/10 per role afterwards.
- [x] Crawler clicked "Sign out" mid-crawl (booking form never captured, false edges). Sign-out is now clicked last; a lost session triggers re-login. 18 tests in `backend/tests/test_login_and_crawl.py`.
- [x] `DA-PAT-02` and `DA-PAT-03` succeeded before any action. The patient overview now lists only date, type and doctor; diagnosis and status are on Medical Records. Vitest guards every text task against passing on its start page.
- [x] `DA-PAT-04` (db) could not be checked. Dashboard A exports its data at `GET /api/state` (test-only, read-only, no accounts); the adapter mirrors it into in-memory SQLite (`state_url`, `state_tables`), which also enables table hashes at reset.
- [x] `DA-DOC-03` could not be checked, and its record-count query was true before any action. It is now a text outcome matching the roster row with its count. All 10 tasks verified live: unsatisfied at start, satisfied after the action.
- [x] Agent findings left synthesis with no severity. Missing severity is now derived from impact (by issue type, else category) and frequency (runs showing the issue, capped at 3). Supplied severity is kept.
- [x] Different findings on one element were merged. `FindingSchema` has an optional `issue_type` (read from agent evidence when unset); without a type, only matching evidence is merged.
- [ ] Team: confirm the severity impact table in `synthesis/severity.py` and the additive `FindingSchema.issue_type` field.
- [ ] Reload tasks (`python scripts/load_tasks.py`) into every database that holds the old definitions; Supabase has not been loaded by this work.
- [x] T6 UX agent now sets `issue_type`; [ ] axe and detector producers must set `issue_type`, or reworded duplicates will not merge across runs or match in run diffs.
- [ ] CLI `--outcome-url` paths never match full node URLs ("No path ... to outcomes").
- [ ] Crawl summary sets `dashboard` to the role name (`patient`) instead of `dashboard_a`.
- [ ] `dashboard_a` is only in `dashboards.example.json`; the default `dashboards.json` does not exist.
- [ ] Low and high persona drafts were very similar on the one form tried (`of-01`); check more forms.
- [ ] `openai/gpt-oss-120b` is text-only; T6 preflight found `qwen/qwen3.8-27b` accepts images. Agree the fixed experiment model with the team.
- [ ] Supabase `DATABASE_URL` must start with `postgresql+psycopg://` (document in setup notes).

---

## Next up (Taha) — after T8/T1a/T3/T1b/T4a/T7a

All six follow-up tasks plus T5 were completed on isolated branches with zero file conflicts (verification: 159 backend tests in `tests/`, 25 T5 service tests, 22 dashboard tests, typecheck/lint, task dry-run, 60-item dataset validation). T5 produced `POST /persona-specs/draft`, 10 synthetic owner forms, and 60 field-level labelled items; the forms' generic medical terms were privately checked against the planted list (0 overlaps). Remaining work:

| Order | Task | Branch | Depends on | Done when |
|---|---|---|---|---|
| 1 | T6 UX agent + RAG | `feat/t6-ux-agent-rag` | A1, T4, T7 | Service/API/CLI done: 45 Nielsen chunks, hash-768 retrieval, VLM critique with citations, groundedness check; preflight + real vision model run still pending |
| 2 | T4a live crawl (remainder) | `feat/t4a-live-crawl` | Playwright + Chromium | Install Playwright, crawl Dashboard A as patient/doctor, commit `graph.json`/`analysis.json` artifacts |
| 3 | T7a/T8 API exposure | `feat/synthesis-diff-api` | T7a, T8 | `POST /synthesis` + `POST /diff` routes registered in `main.py` (deliberately left out of parallel branches to avoid conflicts) |
| 4 | Unmarked domain-jargon list | `feat/domain-jargon` | A4 | One word per line for `PersonaEngineConfig.domain_jargon_file`, reviewed by owner |
| 5 | Ali's persona-spec annotation + κ | `eval/datasets/persona_spec` | Ali availability | Blank sheet in `eval/results/persona_spec/`; Ali returns independent CSV; compute κ before reconciliation |

**Blinding guard:** T2 is merged but its labels must not be used until Ali freezes Persona Engine parameters.

---

## Setup for Taha's work (T1–T8) — for partners

Work from `feat/Taha-work`. That branch already contains all T1–T8 branches plus the crawler/login fixes; do **not** merge the individual task branches separately.

### 1. Python backend and environment

```bash
python -m venv .venv
source .venv/Scripts/activate        # Windows Git Bash; use .venv/bin/activate on macOS/Linux
python -m pip install -r backend/requirements.txt
python -m playwright install chromium
cp .env.example .env                 # never commit .env
```

Local/offline `.env` is fine with `LLM_PROVIDER=mock`, `LLM_MODEL=mock-model`. For real Groq calls (including T6 screenshots), set:

```dotenv
LLM_PROVIDER=openai
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_API_KEY=<your Groq key>
LLM_MODEL=qwen/qwen3.8-27b
LLM_MODEL_VERSION=qwen/qwen3.8-27b
LLM_TEMPERATURE=0
LLM_MAX_OUTPUT_TOKENS=2000
```

`openai/gpt-oss-120b` is text-only, so do not use it for T6 screenshots. T6 preflight selected `qwen/qwen3.8-27b`; its price is not in `backend/config/llm_pricing.json`, so cost is logged as `NULL` rather than guessed. Add pricing before cost comparisons.

For Supabase use the **session pooler** and the `psycopg` scheme, e.g. `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@aws-1-ap-southeast-1.pooler.supabase.com:5432/postgres`. Do **not** run `alembic upgrade head` against the shared Supabase DB until the team confirms it is ready; use local SQLite first.

### 2. Database, tasks, and dashboard config

```bash
cd backend && python -m alembic upgrade head && cd ..   # local SQLite/Postgres only
python scripts/seed_db.py                              # synthetic evaluation datasets
cp backend/config/dashboards.example.json backend/config/dashboards.json
python scripts/load_tasks.py --dry-run
python scripts/load_tasks.py                           # upserts the 10 Dashboard A tasks
```

Keep `dashboards.json` local; it contains demo credentials only, but it is not a place for real secrets.

### 3. Dashboard A (clinic)

```bash
cd dashboards/dashboard_a_clinic
npm install
npm run dev                                            # http://localhost:3001
```

Demo accounts: patient `sara@example.com` / `patient123`, doctor `lina@clinic.example` / `doctor123`. `POST /api/reset` restores seed state; `GET /api/state` is the read-only test mirror used for `db` outcomes and reset hashes.

### 4. Crawler / navigation graph (T4/T4a)

With Dashboard A running:

```bash
python -m pip install -r backend/app/services/crawler/requirements.txt
python -m playwright install chromium
python backend/app/services/crawler/cli.py \
  --base-url http://localhost:3001 --role patient \
  --email sara@example.com --password patient123 \
  --start-path /login --outcome-url /patient/records \
  --max-pages 25 --max-depth 3 \
  --output-dir crawl_output/dashboard_a/patient \
  --tasks data/planted_issues/dashboard_a/tasks.json \
  --start-url http://localhost:3001/patient \
  --analysis-out crawl_output/dashboard_a/patient/analysis_graph.json
```

Repeat for the doctor with `--role doctor --email lina@clinic.example --password doctor123 --outcome-url /doctor/patients --start-url http://localhost:3001/doctor`. Feed `analysis_graph.json` to `scripts/analyze_results.py --nav-graph`.

### 5. T5 / T6 / T7 / T8 services

```bash
# T5 persona specs
python scripts/build_persona_specs.py draft --out eval/results/persona_spec/drafts.json
python scripts/build_persona_specs.py confirm --drafts eval/results/persona_spec/drafts.json --out eval/results/persona_spec/confirmed.json

# T6 UX agent with RAG
python scripts/ux_agent.py ingest-kb
python scripts/ux_agent.py preflight
DOM_FILE=crawl_output/dashboard_a/patient/nodes/patient-abc.html
python scripts/ux_agent.py critique \
  --dom "$DOM_FILE" \
  --task-description "Book an appointment" --role patient --task-id DA-PAT-04
python scripts/ux_agent.py evaluate \
  --dataset eval/datasets/ux_critique/ux_critique_set_v0.1.0-synthetic.json \
  --out eval/results/ux_agent --screenshot-root eval
```

T7 synthesis and T8 run-diff are libraries (`backend/app/services/synthesis`, `backend/app/services/report_diff`); they have no API route yet. T6 findings are returned, not persisted, and always carry `source="ux_agent"` and an `issue_type`.

### 6. API and tests

```bash
cd backend && uvicorn app.main:app --reload             # /docs includes POST /persona-specs/draft, /ux-agent/critique
python -m pytest -q                                     # full suite: 196 passed (~6-7 min with Chromium)
python -m pytest -q -m "not browser"                    # fast subset
python -m pytest app/services/ux_agent/tests -q
python -m pytest app/services/persona_spec_builder/tests -q
```

Team rules still apply: every model call goes through the shared `LLMClient`, API keys stay in environment variables only, and planted-issue labels stay unread until Ali freezes the Persona Engine parameters.


---

## Assignment 3 Sections 8-9 (Ali) - live checklist at http://localhost:3000/results (`GET /evaluation/summary`)

- [x] Agent metrics (success, steps, tool-call success, first-reply validity), baseline C1/C2 vs C3, latency median/p95, failure/fallback rate, cost per request (Groq prices from GroqDocs: confirm before reporting), error analysis (`docs/error_analysis_pilots.md`, >=10 examples grouped by cause with actions), live results page.
- [x] `docs/ai_tools_declaration.md` drafted (Ali to complete his own contribution line; Taha/Hasan add theirs).
- [ ] Freeze Persona Engine parameters (`scripts/freeze_persona_config.py`) - gates planted-label access.
- [ ] Dashboard A: owner-confirmed patient/doctor personas (Taha), then first C1/C2/C3 low/high experiment on A.
- [ ] Real judge/UX evaluation sets (current ones are synthetic); agents' test set = planted labels (after freeze).
- [ ] Supervisor approval evidence, track declaration confirmed by supervisor, deployed app link (H6) - team items for the GCR package.

---

## Assignment 4 (final project): Ali's work, branch `ali/assignment4` (see `docs/assignment4_compliance.md` for the rubric mapping)

- [x] Persona Engine parameters frozen: `primary-v1`, SHA-256 `4276b306…`, base commit `f61f850` (`backend/config/persona_engine/primary-v1.frozen.json`). **Planted labels may now be requested** (Dashboard B's private labels are Hasan's; Dashboard A's are in `data/planted_issues/`).
- [x] Pre-registered experiment plan and model-selection rule (`docs/experiment_plan.md`); driver `scripts/run_primary_plan.py` (Stage 1 model comparison, then the primary 150-run experiment on Dashboard B).
- [x] Docker: Dockerfile per service, `docker-compose.yml` (one command), `docs/deployment.md`; CI workflow `.github/workflows/ci.yml`; secret scanner `scripts/scan_secrets.py`.
- [x] AI observability: prompt hash/version logged per call, `GET /evaluation/llm-calls`; spend cap per experiment; OpenRouter pricing for cheap pinned models.
- [x] Robustness and safety suite (26 cases) with real-model results in `docs/results/robustness/`; human-evaluation tooling; reproduction script; paper generator (`paper/`); pitch (`docs/pitch/`); demo script and viva notes; AI card and architecture update.
- [x] Launch a run batch from the Runs page (`POST /experiments/launch`).
- [x] Setup page rebuilt: dashboard dropdown with live health, register a new dashboard (`POST /dashboards`, HTTP reset URL only, passwords never returned), roles loaded per dashboard, task templates from stored tasks, per-task "Test outcome" dry run (`POST /dashboards/{name}/check-outcome`), and "Save and run".
- [x] Test any website (outside this computer) with an ownership/permission confirmation (`permission_confirmed`), and describe a specific tester in plain words: 9 multiple-choice questions plus a goal become a persona (`POST /personas/interview`, fixed point rules for literacy/digital skill, constraints, narrative). Described personas run as C1 vs C2 vs C3 (`custom_persona` launch option). UI steps: Site, Testers, Tasks, Launch. Not yet clicked through in a browser.
- [x] "Add my own site" needs no address: `GET /dashboards/discover` scans the computer for running web pages, a small model (`setup_site_finder`) names and describes them and suggests user kinds; the owner just picks one.
- [x] Connect a site with an address and test logins only (`POST /dashboards/connect`: login form, field selectors, start page and name are detected; wrong passwords are reported). After launching, Setup opens the site workspace (`/dashboards?site=...`): live site, runs, report, Run again. `/runs` and `/findings` accept `?dashboard=`.
- [x] Setup simplified to three steps (Site, Tasks, Launch): AI task suggestions (`POST /dashboards/{name}/suggest-tasks`, logged as `setup_task_suggester`), automatic low/high persona pair with one confirmation, optional "no data reset" mode (labelled in results), and save-and-launch with live progress.
- [x] Sign up first: for each role on an outside site the owner can pick "Create a test account for me" (default) instead of typing a login. The server finds the sign-up page, fills the form with synthetic data (`example.com` e-mail, random password, only terms boxes ticked), signs in with the new account and shows the credentials once; captcha, e-mail verification and rejected forms stop with a plain-language message. Tested against a local fake site; not yet tried on a real external site or clicked through in a browser.
- [ ] Follow-up: sign-up cannot handle captchas, e-mail verification or multi-page sign-up wizards (falls back to asking for a manual test account).
- [x] Review and Report use plain run names instead of ids: each test reads "✓ Passed / ✗ Failed / ⏸ Gave up · task · who tried it", Review picks a test (filter: all / problems / passed) and then its problems, and Report cards say which test they came from and link to it (`/review?run=..&finding=..`). Not yet clicked through in a browser.
- [ ] Follow-up (Taha): connect the real persona-spec builder to Setup (it still uses a template narrative).
- [ ] **Hasan:** public deployment (H6) using `docs/deployment.md`; share Dashboard B's private planted-issue labels and review labels (CSV format in `docs/reproducibility.md`) so recall, precision and false-alarm rate can be computed.
- [ ] **Taha:** owner-confirmed patient/doctor personas for Dashboard A (then run the same design on A: `python scripts/run_primary_plan.py --dashboards dashboard_a dashboard_b --model <selected>`); `POST /diff` route for the before/after page; fill the AI card rows for your components (model/version/prompt).
- [ ] **Everyone:** two independent raters for the human evaluation (`python scripts/human_eval.py make-sheets`); combined AI-tools declaration; supervisor approval of proposal v3; open a PR for `ali/assignment4` and have someone else review it; add the instructor as a repository collaborator.
- [ ] Verify the full-stack `docker compose up --build` and a green GitHub Actions run once the branch is pushed.
