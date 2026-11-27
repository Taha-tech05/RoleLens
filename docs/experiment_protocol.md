# Experiment protocol (A6)

## Design
2 dashboards x 2 roles x 5 tasks = 20 task combinations; configurations C1, C2-low, C2-high, C3-low, C3-high (5); 3 repetitions -> **300 runs**
(`randomizer.generate_run_specs`, tested = 300). The primary target is low and high levels; medium is supported but not part of the primary experiment.

## Controls (identical for all conditions)
same model + version, temperature 0, step budget 35, token budget, tasks/expected outcomes, persona text (C2 = C3), starting state (reset before every run),
analysis pipeline. Only C3 passes observations through the Persona Engine. Patience can end a C3 run earlier, never later.

## Order and reproducibility
Specs are sorted canonically, then shuffled with `random.Random(seed)`; the seed and the full `RunMatrixConfig` are stored on the `experiments` row, so the order can be
reconstructed (tested). Conditions interleave. Experiment id = hash of (name, seed, config); re-creation is idempotent (unique `(experiment_id, run_key)`).

## Per-run procedure (`ExperimentRunner.execute_run`)
1 load run row, 2 load task and persona, 3 `reset(dashboard, role)` (restore snapshot, clear sessions/caches, **new** Playwright context, open start page, hash tables+DOM),
4 pick provider by condition, 5 run agent, 6 outcome check on the real final state, 7 extract agent findings, 8 store outcome/costs/latency/persona config,
9 mark `completed` **only after a valid outcome exists**.

## Resumability
Statuses pending -> running -> completed | failed. A failed run is retried (`max_attempts`, default 2) then marked failed. After a hard crash `recover_incomplete` returns `running`
runs to pending; `claim` wipes their partial trace/findings so nothing is duplicated; completed runs are never re-run (tested with a simulated crash).
Costs are summed from `llm_calls` of the current attempt only.

## Definitions
* success: expected end state reached (path-independent; judge-based outcomes flagged `judge_based`).
* steps: executed trace steps (a forced give_up counts as a step). backtracks: see persona_engine.md. abandoned: explicit or forced give_up (running out of the 35-step budget is **not** abandonment; see `termination_reason`).
* latency: wall-clock seconds per run (`llm_latency_s` also exported).

## Pilot, then full run
1. Pilot of 10 runs unattended (`scripts/run_experiment.py --fixture --pilot 10`), verify logs/outcomes/CSV, demonstrate resume. 2. Freeze the Persona Engine parameters. 3. Full experiment on Dashboard A
(Dashboard B through the same adapter once integrated). The full experiment **requires a frozen config** and a real provider; mock-LLM data is stamped `llm_provider=mock` and the analysis prints a banner on every plot.

## Status
Pilot and a 75-run fixture experiment were executed with the **mock** policy on the **synthetic** site as pipeline validation only. No real-dashboard or real-LLM experiment has been run.
