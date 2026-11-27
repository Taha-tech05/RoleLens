# Taha — Execution Plan

Dependency-based plan for tasks T1–T8 in `docs/pending.md`. Goal: identify work that can be owned end-to-end on a separate branch without waiting on Ali (backend/LLM scaffolding) or Hasan (Dashboard B).

## Dependency assessment

| Task | Depends on others? | Verdict |
|------|-------------------|---------|
| T1 Dashboard A | No | Fully independent — start now |
| T2 Planted issues | Only own T1 | Independent of teammates (keep private from Ali) |
| T4 Crawler | Only own T1 (site to crawl) | Independent of Ali/Hasan |
| T7 Synthesis | Finding schema (agreed contract) | Buildable with synthetic findings |
| T8 Run diff | T7 fingerprint contract | Buildable with synthetic findings |
| T3 Task/outcome models | Soft — A1 backend skeleton (Ali) | Needs interface coordination to avoid conflicts |
| T5 Persona spec builder | A1 shared LLM client + T4 | Blocked on Ali's client |
| T6 UX agent RAG | A1 LLM client + pgvector + KB | Blocked on Ali's infra (KB chunk writing can start early) |

**Truly self-contained branches (no teammate dependency): T1, T2, T4, T7, T8.**

## Branch plan

### Wave 1 — start now, zero external dependencies

**1. `feat/t1-dashboard-a-clinic`** — T1
- Scaffold Next.js app in `dashboards/dashboard_a_clinic/`
- Patient + doctor logins, sidebar nav, record tables, booking form, synthetic seed data
- Verify: app runs, both roles log in, booking flow works
- Unblocks T2 and T4, so do it first

**2. `feat/t4-crawler-nav-graph`** — T4
- Playwright crawler in `backend/app/services/crawler/`
- BFS over clickable elements → nodes (DOM + screenshot) / edges (actions)
- Shortest paths to outcome page
- Can start against a staging URL, then target Dashboard A

**3. `feat/t7-synthesis-findings`** — T7
- `backend/app/services/synthesis/` as pure functions
- Fingerprint = role + task + page + element + issue type; dedup, source tagging, severity formula, grouping
- Verify: unit tests on hand-built synthetic `Finding` objects — no DB/LLM needed

**4. `feat/t8-run-diff`** — T8
- `backend/app/services/report_diff/`, matches findings by fingerprint
- Classify resolved / still-present / new
- Build against the T7 fingerprint contract (or a stub if T7 not merged yet)

### Wave 2 — depends only on own work

**5. `feat/t2-dashboard-a-planted-issues`** — T2 (after T1)
- ≥25 planted problems + ≥25 matched clean screens in `data/planted_issues/`
- Fill planted-issue label format, write 5 tasks with expected outcomes
- **Blinding:** PR reviewer must be Hasan, not Ali. Keep this branch/PR off Ali's review queue.

**6. `feat/t3-task-outcome-schemas`** — T3 (coordinate with Ali on A1)
- `backend/schemas/task.py` (Task + expected_outcome URL/text/db) + endpoints
- Confirm with Ali where schemas/endpoints live so you don't collide with his FastAPI skeleton
- Verify: outcomes are checkable (validation for each type)

### Wave 3 — blocked until Ali's A1 (shared LLM client, pgvector) lands

**7. `feat/t5-persona-spec-builder`** — T5 (needs T4 + shared client)
**8. `feat/t6-ux-agent-rag`** — T6 (needs shared client + pgvector)
- Early-start piece: write the 100+ Nielsen/Shneiderman KB chunks in `data/knowledge_base/` — content work needs nothing from Ali.

## Recommended sequence

```
T1 ──► T4 ─┐
   └─► T2  │
T7 ──► T8  │
T3 (coordinate) ──► T5 ──► T6   (after A1)
```

Start with T1, then pick up T4 / T7 / T8 in parallel branches; T2 once Dashboard A exists; keep T3 light until Ali's skeleton is stable.

## Status log

- [x] T1 on `feat/t1-dashboard-a-clinic`: Next.js app at `dashboards/dashboard_a_clinic` — patient/doctor auth, sidebar, records, booking. `npm run typecheck`, `npm run lint`, `npm run build` pass; auth guards + booking API smoke-tested (patient login → /patient 200, wrong-role → 307, booking → 201).
