# Error analysis

Failure examples found: **59** (59 agent/environment, 0 infrastructure). Required minimum: 10 -> met.

## invalid_first_reply_retried (agent, n=48)
**What will be done:** Retry-once fallback absorbed it. Track the rate per model; prefer a model with a lower first-reply invalid rate.

- run `dc6852a2dcca9ae95a6c` C3-high DB-TEA-05 step 2: reply contains no JSON object
- run `dc6852a2dcca9ae95a6c` C3-high DB-TEA-05 step 4: reply contains no JSON object
- run `9f3267328789e5d40d0f` C1 DB-STU-01 step 11: Extra data: line 3 column 1 (char 159)
- run `f189b8423c29098ba36e` C1 DB-TEA-05 step 1: Extra data: line 3 column 1 (char 142)

## patience_budget_forced_give_up (agent, n=8)
**What will be done:** Expected C3 behaviour, not a bug. Record as an agent-found issue; check with the sensitivity configuration (one step more patience) that the effect is robust.

- run `b06f8fe409dd94b01d4b` C3-low DB-TEA-01: forced give_up after 7 steps, 0 back-tracks
- run `b29b638f0c2e685d6a80` C3-low DB-TEA-03: forced give_up after 4 steps, 0 back-tracks
- run `370aed2335fe17098686` C3-high DB-STU-05: forced give_up after 8 steps, 1 back-tracks
- run `3de3a0a07a77d79d5c78` C3-low DB-TEA-05: forced give_up after 4 steps, 0 back-tracks

## finished_but_end_state_not_reached (agent, n=1)
**What will be done:** Agent believed it was done but the end-state check failed: strongest evidence of a misleading UI (candidate agent-found issue); verify the outcome query is not too strict.

- run `f4005a18b3d751365e20` C2-low DB-TEA-02: agent called finish; check: no matching row

## invalid_model_output (agent, n=1)
**What will be done:** Retry-once already applied. If frequent, tighten the JSON-format instructions identically for all conditions or use a model with reliable JSON output.

- run `ed00feda3fb88a03a4f9` C3-high DB-TEA-05: second invalid reply, run stopped

## action_failed (agent, n=1)
**What will be done:** Element not clickable/available or hover blocked by persona level; check whether the control is hidden/unlabelled (the intended constraint) or a real defect.

- run `eb657228394946d3f7e1` C3-low DB-TEA-05 step 2: hover on '[unfamiliar word]': hover has no effect here
