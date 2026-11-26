# Pending Tasks — RoleLens

Task tracking for the three team members. Based on `RoleLens_Team_Task_Guide.pdf`.

**Rule:** after every feature is implemented, update this file (see `CLAUDE.md`).

---

## Muhammad Ali — Research core (Persona Engine, agents, experiment)

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| A1 | Project setup and logging | week 1 | FastAPI skeleton, health endpoint, PostgreSQL + pgvector (Docker Compose), tables (runs, trace_steps, tasks, personas, findings, labels), shared LLM client wrapper (logs model/tokens/cost/latency), README | [ ] |
| A2 | Snapshot reset | week 1 | Seed database dumps with synthetic data; restore dump, clear sessions/caches, fresh Playwright context; hash initial state | [ ] |
| A3 | Persona agents | weeks 2–3 | GenAI component; loop: observation → model action → Playwright → trace step; fixed settings (temp 0, step budget 35, same model); prompt variants C1/C2/C3 | [ ] |
| A4 | Persona Engine | weeks 2–3 | **Hard part.** Enforce literacy/digital-skill limits in code: reading budget, vocabulary filter, icon/hidden-control gating, patience budget; sensitivity config; freeze params end of week 3 | [ ] |
| A5 | Outcome checker | week 3 | URL match, text present, database query row; return success/failure + evidence | [ ] |
| A6 | Experiment runner | weeks 3–5 | Run list: 2 dashboards × 2 roles × 5 tasks; randomize order; run reset before every run; resumable; emits CSV | [ ] |
| A7 | Your labelled sets | week 4 | Judge set (≥50): label run outcomes success/failure using end-state checks | [ ] |
| A8 | Statistics and writing | week 5 | Recall/precision/false-alarm from review labels; Wilcoxon signed-rank tests; H2 check; write Method, Results, Question sections | [ ] |

---

## Taha — Dashboard A, crawler, UX agent with RAG, synthesis

| # | Task | Weeks | Notes | Status |
|---|------|-------|-------|--------|
| T1 | Dashboard A – clinic portal | weeks 1–2 | Small web app (Next.js/Flask); patient + doctor logins; left sidebar navigation, record tables, booking form; synthetic seed data only | [ ] |
| T2 | Planted issues for Dashboard A | weeks 1–3 | **Keep private from Ali.** ≥25 problems + ≥25 matched clean screens; medical jargon, icon-only buttons, hidden/hover-only menus, dead buttons, broken flows; fill planted-issue label format; write 5 tasks with expected outcomes | [ ] |
| T3 | Task and expected-outcome setup | week 2 | Pydantic models and API endpoints for tasks/expected outcomes (URL, text, database type); validate outcomes are checkable | [ ] |
| T4 | Crawler and navigation graph | week 2 | Playwright per role; BFS clickable elements; store pages as nodes, actions as edges, DOM + screenshot; compute all shortest paths to outcome page | [ ] |
| T5 | Persona spec builder | week 3 | GenAI component; LLM prompt from owner form + crawl summary → persona spec (Pydantic); 10 synthetic owner forms; Ali second-annotates | [ ] |
| T6 | UX agent with RAG | weeks 3–4 | **Hard part.** Usability critique grounded in Nielsen + Shneiderman heuristics; write 100+ short knowledge-base chunks; embed into pgvector; VLM critique with citations; code check for groundedness | [ ] |
| T7 | Synthesis: source tagging, dedup, severity, ranking | week 4 | Fingerprint = role + task + page + element + issue type; merge duplicates across runs; keep source tag separate; severity formula; group into usability/accessibility/functional | [ ] |
| T8 | Run diff for before/after | week 4 | Re-run tasks/personas on changed site; match findings by fingerprint; classify resolved/still present/new; expose via API for before/after page | [ ] |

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
