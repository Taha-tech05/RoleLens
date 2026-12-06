# AI card

One entry per AI component. Numbers marked **[pilot]** come from small pilot runs on synthetic dashboards and are not research
results; the final numbers are in the paper and `docs/results/`. Component evaluations 3-6 use small labelled sets built by
the team; most are synthetic and are marked as such.

---
## 1. Persona agent (owner: Ali)

| Field | Entry |
|---|---|
| Purpose | Complete a user task in a real browser through a fixed action space, acting only on the observation it is given; produce traces used to find usability problems |
| Models and versions | Pinned per experiment through `LLM_MODEL` (+ `LLM_MODEL_VERSION`). Pilots: `openai/gpt-oss-20b`, `openai/gpt-oss-120b` (Groq). Comparison set for the final experiment: `deepseek/deepseek-v4.1-flash-1017`, `google/gemini-2.5-flash-lite`, `openai/gpt-oss-20b`. Temperature 0, step budget 35. |
| Prompt | `agent-prompt-v1` (system prompt `BASE_SYSTEM` + persona text for C2/C3); its hash is logged with every call (`llm_calls.prompt_hash`) |
| Data | Synthetic dashboards A (clinic) and B (course), synthetic accounts; no personal data |
| Evaluation | Task success (end-state), steps per task, tool-call success, first-reply validity, back-tracks, abandonment; planted-issue recall/precision/false-alarm (agent-found only); latency (median, p95), cost per request, failure/fallback rate; C1 vs C2 vs C3, mean ± SD over repetitions, Wilcoxon tests. See `docs/results/` |
| Primary experiment | Dashboard B (clean), 150 runs, `deepseek-v4.1-flash-1017`, 3 repetitions: task success C1 100%, C2-low 97% ± 6%, C2-high 100%, C3-low 83% ± 12% (20% abandoned), C3-high 90% ± 10%; differences in the expected direction but not significant (10 task pairs). Full tables in `docs/results/main/` and the paper |
| Pilot figures [pilot] | Real Dashboard B, 10 runs: 9 reached the expected end state; median model-call latency 4.3 s, p95 10.6 s (all stored runs); cost per request about $0.0002 |
| Limitations | Small models sometimes return invalid JSON (retry-once repairs it); results depend on the model family; persona parameters are starting values, not facts about real people; hover-only detection covers CSS `:hover` and marker attributes only |
| Risks | Prompt injection from page text; runaway cost/steps; misleading findings when the model misreads a masked UI (an agent-found issue needs a trace step with an effect) |
| Safeguards | Fixed action space validated by Pydantic; element ids must come from the delivered observation; page text wrapped as untrusted data; step (35), token and per-experiment spend caps; forced give-up by the Persona Engine; every call logged; findings kept separate by `source` |

## 2. Persona Engine (owner: Ali): NOT AI
Deterministic code (reading budget, vocabulary mask from a public frequency list + jargon list, icon/hover gating, error masking, patience).
Evaluated by unit tests (leakage tests, determinism) and through the C2-vs-C3 experiment. Parameters are frozen and versioned.

## 3. LLM judge fallback (owner: Hasan)

| Field | Entry |
|---|---|
| Purpose | Decide task success from the final screen **only** when no code check (URL, text, database) exists; every verdict is marked `judge_based` |
| Models and versions | Real-set evaluation: `deepseek/deepseek-v4.1-flash-1017` (OpenRouter, temperature 0, live). Synthetic set: `claude-haiku-5-5` (answers produced offline and replayed through the real code); cross-model check: `qwen/qwen3.8-27b` (Groq, live). Code: `backend/app/services/outcome_checker/llm_judge.py` |
| Data | Real set `eval/datasets/judge/judge_set_v1.0.0-real` (300 completed runs from Stage 1 and the primary experiment; 265 successes, 35 failures; label = code end-state check; the judge sees only the task and the run's last real screenshot). Synthetic set `judge_set_v0.1.0-synthetic` (57 items: 18 successes, 39 claimed-but-failed) |
| Evaluation results | **Real set (deepseek):** accuracy 0.85, Cohen's κ 0.53, precision 1.00 / recall 0.83 on success; rejected **all 7** false success claims; 0 schema failures (8 items retried once); latency 2.8 s median / 14.2 s p95; $0.0001 per item ($0.029 total). Baseline "trust the agent's claim": accuracy 0.97, κ 0.83 (agents were honest in 293/300 runs), but it accepts every false claim. **Synthetic set (Haiku):** accuracy 0.95, κ 0.87, precision 1.00, recall 0.83 (trust-agent baseline 0.32, κ 0). **Qwen 27B:** accuracy 0.72, κ 0.15 because 53/57 first replies echoed the JSON schema instead of filling it in |
| Limitations | Misses successes whose effect is not visible on the final screen (44 of 46 real-set errors are database tasks, recall 0.72 there); accuracy depends on the model following the output format; no human check of the judge yet |
| Risks | A false "success" would inflate task-success rates; self-preference when the judge and the agent are the same model (200 of the 300 real runs) |
| Safeguards | Fails closed (unusable reply ⇒ "not successful"); schema validation with one repair retry; used only when no code check exists; never sees the end-state check output or the agent's reasoning; every call logged |

## 4. UX agent with RAG (owner: Taha)

| Field | Entry |
|---|---|
| Purpose | Critique a screenshot against Nielsen's heuristics; every finding must cite a retrieved knowledge-base chunk |
| Models and versions | Evaluation: `claude-haiku-5-5` (answers produced offline and replayed through the real code). Preflight model: `qwen/qwen3.8-27b`. Retrieval: deterministic hashed lexical embedding, 768 dimensions (not a model), top-k = 5 over 45 chunks (`kb/nielsen.json`) |
| Data | `ux_critique_set_v0.1.0-synthetic`: 60 screens, 30 with one Nielsen violation, 30 clean |
| Evaluation results | Precision 0.88, recall 0.77, F1 0.82; **0 false reports on the 30 clean screens**; retrieval hit@5 0.90, chunk recall@5 0.39; 0 findings dropped or flagged by the groundedness check |
| Limitations | Misses visibility of system status (N1), aesthetic/minimalist design (N8) and help/documentation (N10); synthetic set built by the team; no no-retrieval baseline yet |
| Risks | Ungrounded or invented critiques; over-reporting on clean screens |
| Safeguards | Findings without a valid retrieved citation are dropped, partial grounding is flagged; findings tagged `ux_agent`, never counted as agent-found |

## 5. Persona spec builder (owner: Taha)

| Field | Entry |
|---|---|
| Purpose | Turn the owner's multiple-choice form and a crawl summary into an unconfirmed persona spec (constraint codes, narrative, suggested tasks) |
| Models and versions | Evaluation: `claude-haiku-5-5` (answers produced offline and replayed through the real code); one repair retry |
| Data | `persona_spec_set_v0.1.0-synthetic`: 10 synthetic owner forms, 60 labelled fields |
| Evaluation results | Macro accuracy 0.78 vs 0.74 for keyword rules; constraints 0.60 (rules 0.77), narrative 0.80 (rules 0.60), suggested tasks 0.95 (rules 0.85); 0 schema failures |
| Limitations | Level with simple keyword rules overall and worse on constraint codes; second annotation pending |
| Risks | A wrong constraint would test the wrong persona |
| Safeguards | Drafts stay unconfirmed until the owner confirms them (`confirmed_by_owner`); the persona loader refuses unconfirmed personas |

## 6. Recommendation writer (owner: Hasan)

| Field | Entry |
|---|---|
| Purpose | Write one concrete, interface-level fix for a ranked finding (no code-level fixes) |
| Models and versions | Evaluation: `claude-haiku-5-5` as writer and as blind A/B rater (answers produced offline and replayed through the real code). Code: `backend/app/services/recommendation_writer`, `POST /findings/{id}/recommendation` |
| Data | 52 findings: 30 UX violations (with screenshots) and 22 dead/broken controls from the detector set |
| Evaluation results | Against a plain baseline prompt, ours wins 31 / loses 21 blind comparisons, rubric total 12.85 vs 12.37 (5 criteria scored 1-3); UX violations 14.33 vs 12.67 (24 wins), dead/broken controls 10.82 vs 11.95 (7 wins); 100% schema-valid, 0 outputs containing code; $0.00045 per item |
| Limitations | Fixes the symptom instead of the cause on dead/broken controls (20 of 34 low scores); 5 recommendations invented a feature; rater is the same model family; human ratings pending (blind sheet ready) |
| Risks | Misleading or invented fixes presented to the site owner |
| Safeguards | Schema-validated output; interface-level only; shown next to its finding and evidence for human review; every call logged |

## Cross-cutting
* **Observability:** every model call is logged with model, prompt hash/version, tokens (provider-reported or flagged estimate), latency, cost and error.
* **Privacy:** synthetic data only; secrets only in environment variables; CI scans files and history for secrets.
* **Human oversight:** reviewers mark findings valid / false positive / resolved; precision is computed from those labels.
