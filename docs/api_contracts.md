# API and data contracts

Shared formats follow Team Task Guide 1.2. Pydantic models are in `backend/app/schemas/`. Additions are marked **(+)** and are
backward-compatible (teammates may ignore them). Nothing owned by a teammate was redefined.

| Format | Owner | Fields (frozen) | Our additions |
|---|---|---|---|
| Task | Taha | task_id, dashboard, role, description, expected_outcome{type,value}, max_steps | **(+)** outcome type `judge` (value `{criteria}`) for outcomes not checkable in code; `max_steps` capped at 35 |
| Persona spec | Taha | role, literacy, digital_skill, constraints, narrative, confirmed_by_owner | persona_id, dashboard (optional) |
| Constrained observation | Ali | page_url, elements[{id, role, visible_text, masked}], text_blocks, step, budget_left | **(+)** element: element_type, enabled, interactable, options, properties |
| Trace step | Ali | run_id, condition, step, action, target_id, screenshot_path, reasoning, reported_issue, timestamp | **(+)** action_input, observation, screenshot_before_path, validation, execution, effects, page_url, target_text, target_descriptor |
| Finding | Taha | finding_id, run_id, source, category, severity, role, task_id, page, element, evidence, fingerprint | **(+)** trace_step_number, optional issue_type. We only write `source="agent"`; our fingerprint is PROVISIONAL |
| Review label | Hasan | finding_id, reviewer, verdict(valid/false_positive/resolved), note | - |
| Planted issue label | Taha+Hasan | issue_id, dashboard, role, page, element, type, flag_name, expected_effect, target_component | read only after the parameter freeze |

## expected_outcome.value forms
* `url`: `"https://h/p"` (exact) | `"/p"` (path match) | `{"url":..., "match": exact|ignore_query|path|prefix|regex}`
* `text`: `"text"` | `{"text":..., "case_sensitive":bool, "regex":bool}`
* `db`: `{"query_id": "...", "params": {...}}` - query text is registered by the dashboard owner in `verification_queries` (read-only SELECT/WITH only; parameters are bound)
* `judge`: `{"criteria": "..."}`

## Outcome response
`{success, outcome_type, verification_method, evidence{...}, actual_value, expected_value, judge_based, reason}`

## HTTP endpoints (Swagger at `/docs`)
| Method | Path | Purpose |
|---|---|---|
| GET | /health | status, database, version, environment |
| POST/GET | /tasks, /tasks/{id} | store/list tasks (stand-in for Taha's T3 API) |
| POST/GET | /personas | store/list persona specs |
| POST | /persona-specs/draft | draft low/high unconfirmed persona specs + checkable task suggestions from an owner form and optional crawl summary; no DB writes |
| POST | /personas/engine-preview | run the Persona Engine on supplied HTML at chosen levels |
| GET | /runs, /runs/{id}, /runs/{id}/llm-calls | run records, model-call log |
| GET | /traces/{run_id} | trace steps (Hasan's replay) |
| GET | /traces/{run_id}/screenshot/{step}?before=bool | screenshot file (path-traversal safe) |
| GET | /outcomes/{run_id} | stored outcome record |
| GET | /experiments, /experiments/{id}, /experiments/{id}/results.csv | status/progress/cost, CSV |
| POST | /experiments/{id}/start | start/resume in a background thread |
| POST/GET | /labels | review labels (Hasan's review UI writes; precision metric reads) |
| POST | /ux-agent/critique | Nielsen-grounded UX critique for one supplied screen; no DB writes; KB must be ingested |

Persona-spec drafts are always `confirmed_by_owner=false`; owner confirmation goes through `POST /personas`. Generated task suggestions use only `url`/`text` outcomes grounded in the crawl summary; anything else is flagged with `needs_owner_outcome=true` for Taha to fill before a run.

Errors: validation -> 422 `{"error":"validation_error","detail":[...]}`; unexpected -> 500 `{"error":"internal_error"}`; not found -> 404.
