"""Run / resume an experiment, then export results.

Synthetic fixture (pipeline check only):
  python scripts/run_experiment.py --fixture --pilot 10 --name fixture-my-model
REAL dashboards (tasks + personas must already be loaded; dashboards.json configured; the site must be running):
  python scripts/run_experiment.py --dashboards dashboard_b --pilot 10 --name pilot-b-<model> --allow-unfrozen
  python scripts/run_experiment.py --dashboards dashboard_a dashboard_b --name primary --persona-config primary-v1
Resume after a crash: add --resume <experiment_id>.  A full experiment REQUIRES a frozen persona-engine config
(scripts/freeze_persona_config.py); --allow-unfrozen is for pilots only.
"""
import argparse
import tempfile
from pathlib import Path

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--fixture", action="store_true", help="use the synthetic fixture dashboard/tasks/personas")
ap.add_argument("--dashboards", nargs="+", default=None, help="real dashboards (names in dashboards.json)")
ap.add_argument("--tasks-per-role", type=int, default=None, help="require/limit tasks per role (design: 5)")
ap.add_argument("--repetitions", type=int, default=3)
ap.add_argument("--pilot", type=int, default=0, help="run only the first N runs of the randomised order")
ap.add_argument("--seed", type=int, default=1234)
ap.add_argument("--name", default="fixture", help="experiment name (use a new name per model)")
ap.add_argument("--resume", default=None, help="experiment_id to resume")
ap.add_argument("--persona-config", default=None, help="frozen persona-engine config version")
ap.add_argument("--allow-unfrozen", action="store_true", help="development/pilot only")
ap.add_argument("--max-runs", type=int, default=None, help="stop after N executed runs")
ap.add_argument("--out", default=None, help="export directory")
ap.add_argument("--database-url", default=None)
a = ap.parse_args()
ROOT = boot(a.database_url)

from app.core.config import get_settings  # noqa: E402
from app.services.browser.playwright_manager import PlaywrightManager  # noqa: E402
from app.services.dashboards.fixture_loader import fixture_matrix, load_fixture, make_mock_llm  # noqa: E402
from app.services.experiments import scheduler  # noqa: E402
from app.services.experiments.exporter import write_findings_csv, write_results_csv, write_traces_jsonl  # noqa: E402
from app.services.experiments.matrix_builder import MatrixError, build_real_matrix  # noqa: E402
from app.services.experiments.runner import ExperimentRunner  # noqa: E402
from app.services.llm.client import LLMClient  # noqa: E402

if not (a.fixture or a.dashboards or a.resume):
    ap.error("choose --fixture, --dashboards <names>, or --resume <experiment_id>")
mock = a.fixture and get_settings().llm_provider == "mock"
llm = make_mock_llm() if mock else LLMClient()
adapter = load_fixture(Path(tempfile.mkdtemp(prefix="clinic_"))) if a.fixture else None
if a.resume:
    eid = a.resume
else:
    if a.fixture:
        cfg = fixture_matrix(seed=a.seed, name=a.name, repetitions=a.repetitions)
    else:
        try:
            cfg = build_real_matrix(a.dashboards, seed=a.seed, name=a.name, repetitions=a.repetitions,
                                    tasks_per_role=a.tasks_per_role, persona_config_version=a.persona_config)
        except MatrixError as exc:
            ap.error(str(exc))
    eid = scheduler.create_experiment(cfg, pilot=bool(a.pilot), limit=a.pilot or None, llm_provider=llm.provider.name,
                                      llm_model=llm.model)
runner = ExperimentRunner(PlaywrightManager().start(), llm, allow_unfrozen_config=a.allow_unfrozen or a.fixture,
                          persona_config_version=a.persona_config)
print(f"experiment_id={eid}  llm={llm.provider.name} model={llm.model}" +
      ("  (DEV MOCK - not research data)" if llm.provider.name == "mock" else ""))
summary = runner.run(eid, limit=a.max_runs)
print(summary)
out = Path(a.out) if a.out else ROOT / "eval" / "exports" / eid
print("results :", write_results_csv(eid, out / "results.csv"))
print("traces  :", write_traces_jsonl(eid, out / "traces.jsonl"))
print("findings:", write_findings_csv(eid, out / "findings.csv"))
runner.reset_manager.close()
runner.pw.close()
if adapter:
    adapter.stop()
