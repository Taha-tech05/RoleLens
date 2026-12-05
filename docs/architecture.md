# Architecture

RoleLens audits role-based web dashboards with LLM persona agents whose literacy and digital skill are **enforced in code** on what
they can observe. This document covers the whole system: diagram, components and responsibilities, data model, and which parts use AI
and which are deterministic code.

## 1. System diagram

```mermaid
flowchart LR
  Owner([Owner / evaluator]) --> UI[Next.js UI<br/>setup, runs, report, review, results]
  UI -->|REST| API[FastAPI backend]
  API <--> DB[(PostgreSQL + pgvector)]
  API --> Runner[Experiment runner<br/>seeded order, resume, spend cap]
  Runner --> Reset[Snapshot reset<br/>restore seed, fresh browser, state hash]
  Reset --> Sites[[Dashboard A clinic<br/>Dashboard B course]]
  Runner --> Agent[Persona agent loop]
  Agent -->|only this view| Engine{{Persona Engine<br/>reading, controls, vocabulary,<br/>errors, patience}}
  Engine --> Browser[Playwright browser]
  Browser --> Sites
  Agent -->|prompt + observation| LLM[Shared LLM client<br/>logs model, prompt version,<br/>tokens, latency, cost]
  LLM --> Provider[(Model provider<br/>OpenRouter / Groq)]
  Runner --> Outcome[Outcome checker<br/>URL, text, DB query, judge fallback]
  Outcome --> Sites
  Crawler[Crawler + nav graph] --> Sites
  Det[Deterministic checks<br/>axe-core, dead controls] --> Sites
  UXA[UX agent + RAG] --> LLM
  Agent --> Trace[Trace + screenshots]
  Trace --> DB
  Synth[Synthesis, severity, run diff] --> DB
  Eval[Evaluation: metrics, stats, plots,<br/>error analysis] --> DB
```

## 2. Components and responsibilities

| Component | Responsibility | Owner | AI? |
|---|---|---|---|
| Persona Engine (`services/persona_engine`) | Turns literacy/digital skill into enforced limits on the observation (reading budget, vocabulary mask, icon/hover gating, error masking, patience); forced `give_up`; frozen, versioned parameters | Ali | **No** (deterministic) |
| Persona agent (`services/persona_agents`) | LLM loop: observation, one JSON action (fixed action space), validate and retry once, execute, screenshot, trace | Ali | **Yes** |
| Shared LLM client (`services/llm`) | Single entry for every model call; retries rate limits; logs model, prompt hash/version, tokens, cost, latency, errors | Ali | wrapper |
| Snapshot reset (`services/reset`) | Restore seed snapshot, clear sessions, fresh browser context, deterministic hash of tables + DOM | Ali | No |
| Outcome checker (`services/outcome_checker`) | End-state success: URL, text, approved read-only DB query; LLM judge only when no code check exists | Ali (+ Hasan judge) | No (judge fallback: yes) |
| Experiment runner (`services/experiments`) | Run matrix, seeded randomisation, reset before every run, resumable, retries, spend cap, CSV/trace export | Ali | No |
| Evaluation (`services/evaluation`) | Metrics, Wilcoxon tests, plots, performance, error analysis, CSV-driven analysis | Ali | No |
| Dashboards A and B (`dashboards/`) | Synthetic test sites with feature-flagged planted issues | Taha / Hasan | No |
| Crawler + navigation graph | BFS crawl, shortest valid paths (efficiency metric) | Taha | No |
| Persona spec builder | Draft persona specs from owner form + crawl summary | Taha | **Yes** |
| UX agent with RAG | VLM critique grounded in Nielsen chunks, groundedness check | Taha | **Yes** (embedder is a deterministic hash) |
| Deterministic checks | axe-core, dead-control probe, broken flows | Hasan | No |
| Recommendation writer, LLM judge | Interface-level fixes; task-success fallback judge | Hasan | **Yes** |
| Synthesis, run diff | Source tagging, dedup, severity, ranking, before/after by fingerprint | Taha | No |
| Frontend | Setup, run status, report, review/replay, before/after, dashboards, Persona Engine view, results | Hasan (+ Ali pages) | No |

**Design rules that matter:** the agent receives only what an observation provider returns, and the executor rejects any element id not in
that observation; the Persona Engine edits the agent's copy and never the real page; the outcome checker reads the real page/DB, so
filtering cannot change success; agent-found findings are tagged `source=agent` and never merged with detector findings; C2 and C3 share
the same prompt-building code.

## 3. Data model

```mermaid
erDiagram
  experiments ||--o{ runs : contains
  runs ||--o{ trace_steps : has
  runs ||--o{ findings : yields
  runs }o--|| tasks : "task_id"
  runs }o--o| personas : "level"
  runs ||--o{ llm_calls : "run_id (no FK)"
  findings ||--o{ labels : "review labels"
  snapshots ||--o{ runs : "start state"
  persona_engine_configs ||--o{ runs : "frozen version"
  kb_chunks }o--o{ findings : "ux_agent citations"
```

| Table | Purpose / key columns |
|---|---|
| `tasks`, `personas` | Owner-authored tasks (expected outcome type/value) and owner-confirmed persona specs |
| `experiments` | seed, full run-matrix config, model, status; reconstructs the run order |
| `runs` | condition, level, status, success, outcome JSON, steps, back-tracks, abandoned, cost, latency, `initial_state_hash`, persona config version |
| `trace_steps` | per step: action, target, reasoning, observation the agent saw, screenshots, validation, execution, effects, engine debug |
| `findings`, `labels` | tagged findings (`agent`, `ux_agent`, `axe`, `detector`) and review verdicts (valid / false_positive / resolved) |
| `llm_calls` | every model call: model, model version, **prompt hash and version**, tokens (+ source: provider or estimated), cost, latency, status, error |
| `snapshots`, `persona_engine_configs` | approved seed snapshots; frozen parameter versions (hash, git commit, timestamp) |
| `evaluation_items`, `kb_chunks` | labelled evaluation sets; RAG knowledge-base chunks with pgvector embeddings |

## 4. Deployment

`docker compose up --build` starts PostgreSQL+pgvector, the backend (migrations and task/persona bootstrap run first), the UI, Dashboard A and
Dashboard B. Dockerfiles exist for each service. Configuration is environment-based (`.env`, never committed); CI scans files and history for
secrets. See `docs/deployment.md`.

## 5. Observability

Every model call is stored in `llm_calls` (model, prompt hash/version, tokens, latency, cost, error). `GET /evaluation/llm-calls` lists recent
calls; `GET /evaluation/summary` and the UI Results tab show median/p95 latency, cost per request, failure and fallback rates, and the
requirement checklist. The experiment runner also enforces a per-experiment spend cap (`EXPERIMENT_COST_CAP_USD`).
