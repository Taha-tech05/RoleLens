# Architecture

```
            +-----------------------------+        +------------------------+
 Task API ->|  ExperimentRunner (A6)      |------->|  PostgreSQL / SQLite   |
 Personas   |  matrix, seed, resume       |        |  runs trace_steps tasks|
            +--------------+--------------+        |  personas findings     |
                           | per run               |  labels llm_calls ...  |
            +--------------v--------------+        +-----------^------------+
            | ResetManager (A2)           |                    |
            | restore snapshot, clear     |                    |
            | sessions, FRESH context,    |                    |
            | hash tables + DOM           |                    |
            +--------------+--------------+                    |
                           | page                              |
   +-----------------------v--------------------------+        |
   | PersonaAgent loop (A3)                           |--------+ trace_steps, screenshots,
   |  observe -> LLM(one action) -> validate(retry 1) |          llm_calls (shared client)
   |  -> execute (Playwright) -> screenshot -> trace  |
   +--------------+-----------------------------------+
                  | observation ONLY via a provider
     +------------+--------------+
     | C1/C2: FullObservation    |   C3: PersonaEngine (A4)
     |  (normal view)            |   extract -> reading -> controls -> vocabulary -> errors -> patience
     +---------------------------+   => ConstrainedObservation (+ forced give_up)
                  |
        OutcomeChecker (A5): URL | text | DB(approved read-only queries) | judge adapter (Hasan)
```

Key design decisions
* **One observation path.** The agent receives only what an `ObservationProvider` returns. The raw extraction (`RawPage`) is internal;
  the action executor additionally rejects any element id that was not in the delivered observation, so the agent cannot reach filtered controls.
* **The real DOM is never modified by the engine** (a test compares `page.content()` before/after). The outcome checker reads the real page/DB, never the
  constrained observation, so filtering cannot change task success.
* **Experimental controls live in one place:** model/temperature/token & step budget come from settings and are identical for all conditions; C2 and C3
  share `build_system_prompt`/`build_user_message` (no argument distinguishes them).
* **Sync SQLAlchemy + sync Playwright**: the runner is a sequential batch process; async would add complexity with no benefit. FastAPI endpoints are sync.
* **SQLite for local/tests, PostgreSQL + pgvector in Docker**: models use portable types (JSON). The Alembic migration enables `vector` on PostgreSQL.
* **Provider-independent LLM client** (`services/llm/client.py`): every call is logged (model, version, tokens + `tokens_source` provider|estimated, cost, latency, status, error, run id, component).
* **Snapshots/adapters**: `DashboardAdapter` isolates how each site restores state; `ExternalDashboardAdapter` is config-driven (reset command, DB URL, logins).

Folder mapping to the Team Guide: `services/persona_agents`, `services/persona_engine`, `services/outcome_checker` match Taha's skeleton names; `app/schemas`
holds the shared Pydantic contracts (guide: `backend/schemas/`).
