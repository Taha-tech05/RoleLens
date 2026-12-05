# AI card

One entry per AI component. Numbers marked **[pilot]** come from small pilot runs on synthetic dashboards and are not research
results; the final numbers are in the paper and `docs/results/`. Entries owned by Taha and Hasan list what the repository shows; fields
they must complete are marked **TODO (owner)**.

---
## 1. Persona agent (owner: Ali)

| Field | Entry |
|---|---|
| Purpose | Complete a user task in a real browser through a fixed action space, acting only on the observation it is given; produce traces used to find usability problems |
| Models and versions | Pinned per experiment through `LLM_MODEL` (+ `LLM_MODEL_VERSION`). Pilots: `openai/gpt-oss-20b`, `openai/gpt-oss-120b` (Groq). Comparison set for the final experiment: `deepseek/deepseek-v4.1-flash-1017`, `google/gemini-2.5-flash-lite`, `openai/gpt-oss-20b`. Temperature 0, step budget 35. |
| Prompt | `agent-prompt-v1` (system prompt `BASE_SYSTEM` + persona text for C2/C3); its hash is logged with every call (`llm_calls.prompt_hash`) |
| Data | Synthetic dashboards A (clinic) and B (course), synthetic accounts; no personal data |
| Evaluation | Task success (end-state), steps per task, tool-call success, first-reply validity, back-tracks, abandonment; planted-issue recall/precision/false-alarm (agent-found only); latency (median, p95), cost per request, failure/fallback rate; C1 vs C2 vs C3, mean ± SD over repetitions, Wilcoxon tests. See `docs/results/` |
| Pilot figures [pilot] | Real Dashboard B, 10 runs: 9 reached the expected end state; median model-call latency 4.3 s, p95 10.6 s (all stored runs); cost per request about $0.0002 |
| Limitations | Small models sometimes return invalid JSON (retry-once repairs it); results depend on the model family; persona parameters are starting values, not facts about real people; hover-only detection covers CSS `:hover` and marker attributes only |
| Risks | Prompt injection from page text; runaway cost/steps; misleading findings when the model misreads a masked UI (an agent-found issue needs a trace step with an effect) |
| Safeguards | Fixed action space validated by Pydantic; element ids must come from the delivered observation; page text wrapped as untrusted data; step (35), token and per-experiment spend caps; forced give-up by the Persona Engine; every call logged; findings kept separate by `source` |

## 2. Persona Engine (owner: Ali): NOT AI
Deterministic code (reading budget, vocabulary mask from a public frequency list + jargon list, icon/hover gating, error masking, patience).
Evaluated by unit tests (leakage tests, determinism) and through the C2-vs-C3 experiment. Parameters are frozen and versioned.

## 3. LLM judge fallback (owner: Hasan)
Decides task success **only** when no code check is possible; every verdict is marked `judge_based`; fails closed on bad replies. Model/version:
**TODO (owner)**. Evaluation: accuracy and Cohen's κ against code-checked end-state labels (`eval/datasets/judge`); human check of the judge: **TODO (raters)**.

## 4. UX agent with RAG (owner: Taha)
VLM critique citing Nielsen-heuristic chunks (45 chunks, `kb/nielsen.json`), citation-groundedness check (drops/flags citations not retrieved).
Retrieval embedder is a deterministic hash (not a model). Model used by the preflight: `qwen/qwen3.8-27b` per the tracker; versions/prompts: **TODO (owner)**.
Evaluation: precision/recall on the UX critique set, Recall@K for retrieval, groundedness; hallucination = findings citing chunks that were not retrieved.

## 5. Persona spec builder (owner: Taha)
LLM drafts a persona spec from an owner form and a crawl summary; one repair retry; drafts are unconfirmed until the owner confirms.
Evaluation: field-level accuracy on 10 synthetic owner forms (60 labelled fields). Model/version: **TODO (owner)**.

## 6. Recommendation writer (owner: Hasan)
One interface-level fix per ranked finding, no code-level fixes. Evaluation: rubric scores (specific, actionable, addresses cause, interface-level,
no invented features) rated by two people with agreement reported. Model/version: **TODO (owner)**.

## Cross-cutting
* **Observability:** every model call is logged with model, prompt hash/version, tokens (provider-reported or flagged estimate), latency, cost and error.
* **Privacy:** synthetic data only; secrets only in environment variables; CI scans files and history for secrets.
* **Human oversight:** reviewers mark findings valid / false positive / resolved; precision is computed from those labels.
