# RoleLens

Persona-based usability auditor for role-based web dashboards (AI-4009 Gen AI).
Layout follows section 1.3 of the team task guide.

## Setup
    python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt
    cd frontend && npm install

## Dashboard B: CourseHub (course portal)
    cd dashboards/dashboard_b_course
    ../../.venv/Scripts/python seed.py      # reset DB to the fixed snapshot
    ../../.venv/Scripts/python app.py       # http://127.0.0.1:5002
    ../../.venv/Scripts/python -m unittest test_app

Test accounts (password `password123`): teachers `t.khan`, `t.malik`; students `s.ahmed`, `s.raza`, `s.iqbal`.
Planted issues are switched by a JSON flags file at the path in `COURSEHUB_FLAGS`; with no file, the site is the clean version.
Planted version: `COURSEHUB_FLAGS=private/flags_all.json`. The `private/` folder (flags and labels) is gitignored; share it only after the Persona Engine parameters are frozen (blinding rule).

## Frontend
    cd frontend && npm run dev              # http://localhost:3000

## Deterministic checks (H2)
    python -m backend.checks.run URL [URL ...] --login USER:PASS --role student --out findings.json
Dead-control probe (`backend/checks/probe.py`, rules in proposal 12.1), broken flows and axe-core
(`backend/checks/page_checks.py`). The probe clicks real controls, so run it on a reset snapshot.

Detector evaluation set (56 labelled controls: working, silent, dead, broken):
    python eval/detector_set/build.py
    python -m eval.detector_set.evaluate        # writes eval/detector_set/results.json

## GenAI components (H3, H4)
`backend/genai/recommend.py` (interface-level fixes + rubric) and `backend/genai/judge.py` (task-success
fallback + accuracy/kappa). The model is passed in as `model(prompt, images) -> text`; plug in the shared
LLM client when it exists. Tests: `python -m unittest backend.genai.test_genai`
