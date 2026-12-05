# Assignment 4 compliance matrix (rubric: 100 marks, track R&D Product)

Source: `Assignment#4.pdf` and `Assignment_4_Evaluation_Rubric_Form.pdf`. Status is computed from the repository and database as of
2026-12-05. **Honest rule:** an item is ✅ only when its evidence exists in the repo or database; ◐ = partly; ○ = not done;
🧑 = needs a person (supervisor, teammates, raters, hosting account) and cannot be produced by code alone.

> Nothing here can guarantee full marks: Stage D (20), Stage E (25) and Stage B (20) depend on a real experiment, real human
> ratings and a public deployment. This file is the work list; `docs/pending.md` tracks progress against it.

## Stage A: eligibility (no marks, but blocks evaluation)
| Check | Needed | Status |
|---|---|---|
| A1 Track and scope | Track approved in Assignment 3; scope changes agreed with the supervisor | 🧑 v3 revision note exists (`docs/RoleLens_Proposal_v3.pdf`); supervisor must approve it |
| A2 Submission complete | Paper, track evidence, README + architecture + AI card, pitch, datasets/results, AI declaration | ◐ see Stages E/F below |
| A3 Access | Instructor access to the repo; deployed product reachable | 🧑 repo is `Taha-tech05/RoleLens`: add the instructor as collaborator; deployment missing (C5) |
| A4 Team present | All members at the demo | 🧑 |

## Stage B: product completeness (20)
| Checkpoint | Evidence | Status / gap | Plan |
|---|---|---|---|
| B1 core features (8) | All core features of the approved proposal working in the deployed product | ◐ built: setup/tasks, persona spec builder, Persona Engine + agents, outcome checker, deterministic checks, UX agent+RAG, synthesis, recommendations, review/replay. **Missing: before/after needs the diff API route; nothing is deployed** | add `POST /diff` route; wire compare page; deploy (C5) |
| B2 end-to-end integration (5) | Real frontend, backend, AI components, data stores | ◐ pieces work; **an experiment is started only by a script, not from the UI** | add "Run experiment" API + UI button; one-flow demo script |
| B3 feedback and scope changes (3) | Assignment-3 feedback addressed; scope changes justified and agreed | ◐ v3 note documents changes | 🧑 list the Assignment-3 feedback received and tick each item off |
| B4 robustness (4) | Handling of errors, invalid inputs, failed AI/API calls, fallbacks, human review | ◐ have: retry-once, forced give-up, rate-limit backoff, provider-reply recovery, fail-closed judge, groundedness check, review UI. **No consolidated failure-injection evidence** | failure-injection tests + a robustness table (also feeds D5) |

## Stage C: engineering and deployment (14)
| Checkpoint | Status / gap | Plan |
|---|---|---|
| C1 Git (2) | ◐ 74 commits, but mine are 3 large ones; PRs were self-merged | small commits on branches, PR per change (this branch: `ali/assignment4`) |
| C2 Containerisation (3) | ◐ Dockerfile + compose exist only for backend + db; **frontend, Dashboard A, Dashboard B have none; compose never run** | Dockerfile per service, one compose file that starts everything; run it |
| C3 Config and secrets (2) | ✅ no API key/password found in history (scanned for the keys used); `.env` ignored | add automated secret scan in CI; re-scan before submission |
| C4 CI/CD and testing (3) | ○ **no `.github/` directory** | GitHub Actions: backend tests, frontend typecheck/lint/build, dashboard tests, secret scan |
| C5 Public deployment (2) | ○ 🧑 needs a host + account | deployment runbook and image set ready; Hasan (H6) / you choose host |
| C6 AI observability (2) | ◐ model, tokens, latency, cost, errors logged; **prompt version not logged** | log prompt hash + label per call; observability view in the UI |

## Stage D: extensive AI evaluation (20)
| Checkpoint | Status / gap | Plan |
|---|---|---|
| D1 datasets (3) | ◐ agents: 57 planted issues (30 A + 27 B), usable only after the freeze; judge set 57 and UX set 60 are **synthetic and below 100**; persona-spec 60; detector 56 | judge set from the real run outcomes (≥100, end-state ground truth); real UX set needs human labels 🧑; justify sizes below 100 |
| D2 metrics (3) | ◐ code exists; real labelled metrics need the sets above | confusion matrices, field accuracy, Recall@K tables |
| D3 comparison of alternatives (4) | ○ no two-alternative comparison with a justified choice | same task set on ≥2 models (gpt-oss-20b, gpt-oss-120b, +1) and C1/C2/C3; choose final model from results; needs higher Groq limits 🧑 |
| D4 error analysis (2) | ✅ 50 examples in `docs/error_analysis_pilots.md`; regenerate after the real runs | rerun `error_analysis.py` |
| D5 robustness and safety (3) | ○ no prompt-injection / noisy / out-of-scope tests | adversarial pages on the fixture + Dashboard B/A copies; measure injection success rate, invalid-output rate; hallucination for generated text (UX agent, recommendations) |
| D6 human evaluation (3) | ○ 🧑 needs ≥2 human raters and agreement | rating sheets + κ tooling ready (`scripts/annotate.py`); judge checked against human labels |
| D7 performance and cost (2) | ✅ tool + Results tab; ◐ needs numbers from the deployed system | rerun on the deployed stack |

## Stage E: R&D paper and evidence (25)
| Checkpoint | Status / gap | Plan |
|---|---|---|
| E1 RQ and related work (5) | ◐ RQ and gap in the proposal; **no critical related-work review with verified, correctly cited references** | write with references verified against the source (a fabricated or nonexistent reference is a deduction of up to 10 marks and can zero the paper) |
| E2 method and design (6) | ◐ documented (`docs/research_method.md`); needs final frozen parameters, ablations, ≥3 repetitions actually run | freeze; run the primary design |
| E3 results and analysis (5) | ○ **no real results**: pilots only; mean±SD + significance tests code exists | run the primary experiment (300 runs), analyse, interpret, state limitations |
| E4 writing (4) | ○ IEEE/Springer paper, 6 to 10 pages | LaTeX IEEEtran source + PDF |
| E5 reproducibility (5) | ◐ scripts exist; no single command that regenerates the main table; logs not packaged | `scripts/reproduce.py`, packaged exports and configs, runbook |

## Stage F: shared documentation and pitch (10)
| Checkpoint | Status / gap | Plan |
|---|---|---|
| F1 README (1) | ◐ has quick start; needs Docker one-command run, deployment link, status | update |
| F2 Architecture doc (2) | ◐ `docs/architecture.md` is mine only | whole-system diagram, data model, AI vs deterministic table |
| F3 AI card (2) | ○ | `docs/AI_CARD.md` per AI component |
| F4 Investor pitch (5) | ○ 🧑 needs the Assignment-3 Lean Canvas | 8 to 10 slides + updated Lean Canvas appendix |

## Stage G: demo and viva (11)
Group demo with ≥2 failure cases (planned: hover-only control under C3-low forced give-up; prompt-injection page; provider rate limit),
every member presents a part; each member answers individually. `docs/DEMO_SCRIPT.md` and per-component viva notes to be written. 🧑

## Deductions to avoid (rubric Table 11)
* **Unverifiable results or references** (up to 10, paper may be zeroed): every number regenerated by a script; every reference checked.
* **Exposed secrets** (up to 3): history scanned clean so far; CI scan added; never paste keys into files.
* **Missing AI tool declaration** (up to 3): `docs/ai_tools_declaration.md` drafted; combine all three members' tools.
* **AI used for deterministic work** (up to 5): the design keeps rules, filters, outcome checks and statistics in code; the LLM is used only for the agent, UX critique, spec drafting, recommendations and the judge fallback.
* **Low individual contribution:** the repository shows 3 commits from me; future work goes in small commits and PRs, and I must be able to explain every part in the viva.
