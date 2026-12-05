# Viva notes (rubric G2: each member explains the architecture, AI components, evaluation, written work and their own code)

These notes are for Muhammad Ali's part. Read the code behind every answer; the viva checks your own understanding, not these notes. Honest limits are as
important as strengths: say what is not measured.

## 30-second summary
RoleLens tests dashboards with LLM persona agents. The Persona Engine enforces literacy and digital-skill limits on the agent's observation in code. The key
comparison is C2 (persona in the prompt) versus C3 (same prompt, enforced observation): only the observation differs, so any difference is caused by enforcement.

## Where things are (your files)
| Topic | File |
|---|---|
| Filters and pipeline | `backend/app/services/persona_engine/{filters/*.py,engine.py,config.py,freeze.py}` |
| Agent loop, prompts, executor, findings | `backend/app/services/persona_agents/` |
| Shared LLM client (retries, logging, prompt versions) | `backend/app/services/llm/client.py` |
| Reset and state hash | `backend/app/services/reset/` |
| Outcome checker | `backend/app/services/outcome_checker/` |
| Experiment runner, matrix, scheduler | `backend/app/services/experiments/` |
| Evaluation (metrics, stats, performance, error analysis, robustness, human eval) | `backend/app/services/evaluation/` |
| Plan, results, reproduction | `docs/experiment_plan.md`, `scripts/run_primary_plan.py`, `scripts/reproduce_results.py` |

## Questions to expect, and what the answer rests on
**Why enforce instead of prompting?** A strong model ignores "you have low literacy" and still reads everything; Hu and Collier find persona prompting gives small effects. Enforcement changes the *input*.
**How does the filter work, and could the agent bypass it?** Observation providers return the only view; the executor rejects ids not in the delivered observation (test `test_agent_cannot_click_element_filtered_from_c3_observation`); leakage tests check secret strings never reach the observation; the engine does not change the real DOM.
**Why is the vocabulary filter not "cheating"?** It uses a public frequency list plus a jargon list and has no access to planted-issue labels (blinding). Parameters were frozen before the experiment (hash and commit recorded).
**Why do C2 and C3 have identical prompts, and how do you know?** Both call `build_system_prompt`/`build_user_message`; a test asserts equality; the prompt text is hashed and versioned per call.
**Why end-state success?** Any valid path counts; next-action agreement penalises valid alternatives. The checker reads the real page/DB, not the filtered observation.
**What does the reset hash prove?** The start state is identical: tables (volatile columns removed) plus normalised DOM. We found and fixed a real instability (asset URLs with changing `?v=` parameters on Dashboard A).
**How did you choose the model?** A rule written before the results (`docs/experiment_plan.md`): first-reply validity at least 85%, then highest C1 success, then cost. It uses no C2-vs-C3 information.
**Why Wilcoxon, and what are its limits?** Paired, non-parametric, per-task means (pairs = tasks). With three repetitions per task the per-task test has too few pairs (smallest exact two-sided p is 0.25), so the across-task test is primary; with 10 tasks only large effects are detectable.
**What is agent-found versus detector-found?** A finding needs a trace step with an effect (failure, back-track, abandonment, confusion, explicit report). Sources stay separate so detectors cannot inflate the agent's numbers.
**What is AI and what is deterministic?** AI: the agent, UX critique, persona-spec drafting, recommendations, judge fallback. Deterministic: Persona Engine, outcome checks, reset, runner, statistics, synthesis. The LLM is never used for arithmetic or rule checks.
**What happens when the model fails?** Rate limits: wait and retry; invalid JSON: retry once then record and stop; provider rejects a valid reply: recover the model's own text and flag tokens as estimated; spend cap stops the experiment; runs are resumable.
**How did you evaluate safety?** 26-case robustness suite scored from traces (injection, noisy pages, out-of-scope); rates with Wilson intervals; 0/12 is not "safe", it bounds the rate below about 24%.
**What are the weaknesses?** Starting-value parameters; synthetic dashboards; one model per experiment; judge and UX evaluation sets are synthetic stand-ins; planted-issue recall/precision and human ratings depend on teammates and raters; hover detection misses JavaScript-only menus.
**What did the AI assistant do, and what did you do?** Be specific and truthful (see `docs/ai_tools_declaration.md`): Claude Code generated and refactored code and tests under your direction; you ran the experiments, reviewed results, made decisions (model, database, scope). You must be able to explain any file.

## Numbers to remember (regenerate before the viva with `python scripts/reproduce_results.py`)
Frozen config `primary-v1` (SHA-256 `4276b306…`, base commit `f61f850`); reading budget 15/40/full words; vocabulary top-5000/20000; patience 2 back-tracks and 15 steps (low), 4/25, 6/35; step budget 35; temperature 0.
