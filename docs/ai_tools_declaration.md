# Declaration of AI tools used (Assignment 3, Section 9)

*Draft for Muhammad Ali (i230008)'s part. Taha and Hasan add their own entries; the group submits one combined declaration.
Edit anything that is not accurate for you: you must be able to explain every part during the viva.*

## AI tools used while preparing the code and documents

| Tool | Used for | What I did myself |
|---|---|---|
| **Claude (Anthropic) through Claude Code** | Generating and refactoring the research backend (A1-A8): FastAPI app, database models and migration, shared LLM client, snapshot reset, persona agent loop, Persona Engine filters, outcome checker, experiment runner, evaluation/statistics code, automated tests, scripts, documentation, the implementation report, and the Results/Dashboards/Persona Engine pages added to the frontend. Also used to debug failures (for example the Dashboard A reset-hash instability and Groq API errors). | Specified the requirements and scope, reviewed the output, ran the tests and pilots, supplied API keys and accounts, made the decisions on model choice, database and merging. **TODO (Ali): add here what you personally read, changed and tested.** |

## AI models used at run time (these are part of the product and the experiment)

| Model | Provider | Used for |
|---|---|---|
| `openai/gpt-oss-120b` and `openai/gpt-oss-20b` | Groq (OpenAI-compatible API) | The persona agents in the pilot runs (C1/C2/C3). One fixed model per experiment, temperature 0. |

Every model call is logged in the `llm_calls` table (model, tokens, latency, status; cost when a price is configured).
No real personal data was sent to any model: all dashboards use synthetic data.

## What is NOT AI
The Persona Engine (reading budget, vocabulary filter, icon/hidden-control gating, error masking, patience budget), the outcome
checker, snapshot reset and state hashing, run scheduling, and all statistics are deterministic code.

## Honest limits of this declaration
* Parts written by Taha and Hasan (dashboards, crawler, spec builder, UX agent, deterministic checks, recommendation writer, LLM judge,
  frontend) are declared by them.
* The proposal text was prepared by the team; add here whether an AI assistant helped with wording.
