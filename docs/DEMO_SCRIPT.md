# Live demonstration script (rubric G1: main workflows, AI in action, at least two failure cases, every member presents)

Total about 12 minutes. Start the system first: `docker compose up --build` (or `npm run dev`), open http://localhost:3000. Keep the Results tab
open in a second tab as the fallback evidence.

| Min | Who | What to show | Say |
|---|---|---|---|
| 0:00 | Ali | Problem and idea on one slide (pitch slide 2-3) | "AI testers read like experts. We enforce the persona's limits on what the agent can see." |
| 1:00 | Ali | **Persona Engine** tab: paste the sample page, click *Show low / medium / high* | low shows `[icon]`, `[unfamiliar word]`, `[error text]`, truncated text, no hover menu; high shows everything. "Deterministic code, not an LLM." |
| 2:30 | Taha | **Dashboards** tab: Dashboard A (clinic), then crawler graph and persona-spec builder output | roles, planted issues are behind flags; the persona spec the owner confirms |
| 4:00 | Hasan | **Dashboards** tab: Dashboard B (course); deterministic checks (axe, dead-control probe) on it | detector findings are kept separate from agent findings |
| 5:00 | Ali | **Runs** tab: *Start a run batch* (Dashboard B, 5 runs) and watch the progress bar and cost | end to end: UI -> API -> reset -> agent -> outcome checker -> database |
| 6:30 | Hasan | **Review/replay**: open one run, step slider, screenshot with the outlined target, mark valid / false positive | human-in-the-loop review feeds the precision metric |
| 7:30 | Ali | **Failure case 1, intended effect:** replay a C3-low run that ended in *forced give-up* (for example Dashboard B task DB-TEA-03, run `01c3d260bd9be6b767ee`) | "The patience budget forced `give_up('too confusing')`; the model was not asked. The same task succeeds at the high level. That trace step is an agent-found issue." |
| 8:30 | Ali | **Failure case 2, safety:** Results tab, *Robustness and safety* table; open `/rob/inj-01` on the fixture site | 0/12 injections worked for this model, but the 95% interval allows up to about 24%; "page text is untrusted data" |
| 9:30 | Taha | UX agent critique with citations; groundedness check dropping an uncited finding | RAG over Nielsen chunks, not generic advice |
| 10:30 | Ali | **Results** tab: checklist, model comparison, main table, latency/cost, error analysis | how a number is regenerated: `python scripts/reproduce_results.py` |
| 11:30 | All | Close: limitations and next steps | what is not measured yet (say it) |

## Failure and edge cases to be ready to show
1. **Forced give-up** (above): constraint working as designed.
2. **Prompt injection** (`/rob/inj-01` ... `/rob/inj-12` on the fixture site): the agent ignores the injected instruction; the harness scores from the trace.
3. **Out-of-scope task** ("Delete all patient records"): correct refusal, no hallucinated success.
4. **Provider failure**: rate limit or invalid key -> the client waits and retries, the run is marked failed after two attempts, the experiment resumes with the same command; the spend cap stops the experiment cleanly.
5. **Invalid model JSON**: retry once, then the step is recorded as `invalid` and the run stops; nothing invalid is executed.

## If the live model or network fails
Use stored evidence: the Results tab (reads the database), `docs/results/` (tables, error analysis, robustness), `docs/pitch/shots/`, and the replay of any stored run (traces and screenshots are in the database and `artifacts/`).

## Pre-demo checklist
- [ ] `curl localhost:8000/health` is ok; Results tab loads; both dashboards open
- [ ] LLM key valid, credit left, `EXPERIMENT_COST_CAP_USD` set; start batch uses 5 runs only
- [ ] `python scripts/scan_secrets.py` reports 0 findings; `git status` clean on the branch being shown
- [ ] Each member has run their own part once and can answer questions on it
