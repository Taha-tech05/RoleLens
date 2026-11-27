# Integration guide: what my backend expects and provides

## From Taha
| Need | Where it plugs in | Until then |
|---|---|---|
| Task format + setup API (T3) | rows in `tasks` (or `POST /tasks`), read by `DbTaskProvider` | synthetic tasks (`SYN-*`) |
| Persona specs (T5) | `POST /persona-specs/draft` produces unconfirmed low/high drafts; owner confirms via `POST /personas` / `scripts/build_persona_specs.py confirm` | synthetic personas |
| Dashboard A + seed script (T1) | entry `dashboard_a` in `backend/config/dashboards.json` -> `ExternalDashboardAdapter` (reset command, DB URL, logins, hash tables, verification queries) | synthetic fixture site |
| Domain-jargon word list (unmarked mix) | `PersonaEngineConfig.domain_jargon_file` (one word per line) | dev placeholder `data/domain_jargon_dev.txt` |
| Navigation graph (T4) | `scripts/analyze_results.py --nav-graph graph.json` ({edges:[{from,to}], tasks:{id:{start,targets}}}) | efficiency reported as *unavailable* |
| Planted-issue labels + clean-screen list | **only after the parameter freeze**: `--planted`, `--clean-screens` | recall / false-alarm / H2-by-issue-group unavailable |
| Persona-spec evaluation set | 60 labelled items in `eval/datasets/persona_spec/`; Ali annotates independently via `scripts/persona_annotation_sheet.py` + `scripts/annotate.py kappa` | blank sheet waiting on Ali |
**Agreement needed:** the finding<->planted-issue matching rule (`metrics.default_matcher`: role + page path + element containment) and the final fingerprint formula.

## From Hasan
| Need | Where it plugs in | Until then |
|---|---|---|
| Dashboard B + seed (H1) | entry `dashboard_b` (his README: `python seed.py` resets the DB; flags via `COURSEHUB_FLAGS`; accounts documented) - see `backend/config/dashboards.example.json` | fixture |
| LLM judge (H4) | `HasanJudgeAdapter(judge_task, llm_client)` wraps his `judge_task(task, trace, screenshots, model)`; calls go through the shared client (`component="outcome_judge"`) | `MockJudge` |
| Review labels | his UI writes `POST /labels` (`finding_id, reviewer, verdict, note`); precision metric reads them (`--review`) | no precision |
| Replay data | `GET /traces/{run_id}` + `/traces/{run_id}/screenshot/{step}[?before=true]` (target outlined) | - |
| Recommendation set | second annotation | not available |
His `ModelFn = (prompt, images) -> text`; ours: `LLMClient.complete(system, messages, component, run_id, images=...)`. `HasanJudgeAdapter._model` bridges them.

## What my backend provides
* Shared LLM client (`app/services/llm/client.py`): use it for every model call (logs model, tokens, cost, latency).
* Shared schemas, `/tasks`, `/personas`, `/labels`, `/runs`, `/traces`, `/outcomes`, `/experiments` endpoints.
* Trace steps with screenshots (before-action screenshot has the target outlined), agent-found findings (`source="agent"`, with `trace_step_number`).
* Persona Engine as a library (`PersonaEngine.process/observe`) and the preview endpoint.

## Blinding
Nothing in this repository reads, requests or uses planted-issue labels. The planted-issue label schema exists only so labels can be loaded **after** the freeze.
