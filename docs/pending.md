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
| T4a | Crawler – nav-graph format alignment | follow-up | `analysis_format.py` converts crawler nodes/edges to `analyze_results.py --nav-graph` shape (`from`/`to`, `tasks{start,targets}`), resolves URL→node ID, reports unresolved; CLI `--analysis-out/--tasks/--start-url`; 30 tests pass. Live crawl not run (Playwright not installed) — commands documented in crawler README. | [x] format; [ ] live crawl |
| T5 | Persona spec builder | week 3 | GenAI component; LLM prompt from owner form + crawl summary → persona spec (Pydantic); 10 synthetic owner forms; Ali second-annotates | [ ] |
| T6 | UX agent with RAG | weeks 3–4 | **Hard part.** Usability critique grounded in Nielsen + Shneiderman heuristics; write 100+ short knowledge-base chunks; embed into pgvector; VLM critique with citations; code check for groundedness | [ ] |
| T7 | Synthesis: source tagging, dedup, severity, ranking | week 4 | Fingerprint = role + task + page + element + issue type; merge duplicates across runs; keep source tag separate; severity formula; group into usability/accessibility/functional. Implemented in `backend/app/services/synthesis`. | [x] |
| T7a | Synthesis – schema alignment | follow-up | `adapters.py`: `to_schema`/`from_schema`/`synthesize_schemas`; `Finding` gains optional `trace_step_number`; source separation preserved. 40 synthesis tests pass. Pipeline-level wiring (no API route yet) done. | [x] |
| T8 | Run diff for before/after | week 4 | `backend/app/services/report_diff`: `diff_runs` matches by fingerprint → resolved / still_present / new; keeps sources separate; JSON-serializable `RunDiff`. 10 tests pass. API exposure pending. | [x] service; [ ] API route |

---

## Hasan — Dashboard B, deterministic checks, recommendation writer

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| H1 | Dashboard B – course portal | weeks 1–3 | **Keep issues private from Ali.** Second site, different structure; student + teacher logins; top navigation tabs, card layout, multi-step submission wizard; synthetic seed data; ≥25 problems + ≥25 clean screens; 5 tasks per role with expected outcomes | [x] `dashboards/dashboard_b_course`; 27 planted issues behind flags (labels private) |
| H2 | Deterministic checks | weeks 2–3 | **Hard part.** Dead-control probe, broken flows, axe-core automation (map results to rule IDs, partial WCAG coverage), detector set (≥50 controls); measure precision/recall | [x] `backend/checks`, detector set in `eval/detector_set` (56 controls, clean + noisy page) |
| H3 | Recommendation writer | week 4 | GenAI component; prompt with finding + evidence + screenshot → one concrete interface change; rubric 1–3 each; recommendation set (≥50) pairs; Ali second-annotates | [~] writer in `backend/genai/recommend.py`; needs shared LLM client (A1) and the ≥50 set |
| H4 | LLM judge fallback | week 4 | Task-success judge with accuracy and Cohen's κ vs end-state checks | [~] `backend/genai/judge.py`; needs shared LLM client and Ali's judge set |
| H5 | Frontend (Next.js) | weeks 1–4 | Setup, run status, report, review/replay, before/after pages | [~] `frontend/`; all pages on mock data until the FastAPI endpoints exist |
| H6 | Deployment | week 4 | Deploy frontend, backend and dashboards | [ ] |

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

- [ ] Taha: confirmed persona specs (T5), unmarked jargon list, live crawler run (T4a), and API routes for synthesis/diff (T7a/T8). Dashboard A reset command + task validation/loading are done (T1b/T3). See `docs/integration_guide.md`.
- [ ] Hasan: Dashboard B tasks/personas for the clean version, real LLM judge (`judge_task`), review labels via `POST /labels`.
- [ ] Ali: freeze Persona Engine parameters (`scripts/freeze_persona_config.py`), then request planted labels; real pilot on Dashboard B/A; paid/higher-limit LLM tier for the 300-run experiment.
- [ ] Second annotation: Ali for Taha's persona-spec set and Hasan's recommendation set (`scripts/annotate.py`); Hasan/Taha for Ali's judge and UX sets.
- Report: `docs/RoleLens_Ali_Implementation_Report.pdf`.

---

## Next up (Taha) — after T8/T1a/T3/T1b/T4a/T7a

All six follow-up tasks were completed in parallel on isolated branches and merged to `main` with zero conflicts (verification: 157 backend tests, 22 dashboard tests, typecheck/lint, task dry-run). Remaining work:

| Order | Task | Branch | Depends on | Done when |
|---|---|---|---|---|
| 1 | T5 persona spec builder | `feat/t5-persona-spec-builder` | A1, T4 | Owner form + crawl summary → Pydantic persona spec; 10 synthetic forms; Ali second-annotates |
| 2 | T6 UX agent + RAG | `feat/t6-ux-agent-rag` | A1, T4, T7 | 100+ KB chunks; pgvector embed; VLM critique with citations; groundedness check. Start KB content in parallel |
| 3 | T4a live crawl (remainder) | `feat/t4a-live-crawl` | Playwright + Chromium | Install Playwright, crawl Dashboard A as patient/doctor, commit `graph.json`/`analysis.json` artifacts |
| 4 | T7a/T8 API exposure | `feat/synthesis-diff-api` | T7a, T8 | `POST /synthesis` + `POST /diff` routes registered in `main.py` (deliberately left out of parallel branches to avoid conflicts) |
| 5 | Unmarked domain-jargon list | `feat/domain-jargon` | A4 | One word per line for `PersonaEngineConfig.domain_jargon_file`, reviewed by owner |

**Blinding guard:** T2 is merged but its labels must not be used until Ali freezes Persona Engine parameters.

