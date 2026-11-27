"""Run ONE persona agent on the synthetic fixture and print the trace (A3 demo).

  python scripts/run_agent.py --task SYN-P3 --condition C3 --level low
Uses the DEV mock policy unless LLM_PROVIDER=anthropic|openai is configured (then a real model drives the agent).
"""
import argparse
import tempfile
from pathlib import Path

from _boot import boot

ap = argparse.ArgumentParser()
ap.add_argument("--task", default="SYN-P3")
ap.add_argument("--condition", choices=["C1", "C2", "C3"], default="C1")
ap.add_argument("--level", choices=["low", "medium", "high"], default=None)
ap.add_argument("--headed", action="store_true")
a = ap.parse_args()
if a.condition != "C1" and not a.level:
    ap.error("--level is required for C2/C3")
tmp = Path(tempfile.mkdtemp(prefix="agent_"))
boot()

from app.core.config import get_settings  # noqa: E402
from app.database.connection import session_scope  # noqa: E402
from app.database.models import Run  # noqa: E402
from app.services.browser.playwright_manager import PlaywrightManager  # noqa: E402
from app.services.dashboards.fixture_loader import load_fixture, make_mock_llm  # noqa: E402
from app.services.experiments.runner import DbPersonaProvider, DbTaskProvider  # noqa: E402
from app.services.llm.client import LLMClient  # noqa: E402
from app.services.outcome_checker.checker import OutcomeChecker  # noqa: E402
from app.services.persona_agents.persona_agent import PersonaAgent  # noqa: E402
from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.engine import FullObservationProvider, PersonaEngine  # noqa: E402
from app.services.reset.reset_manager import ResetManager  # noqa: E402

adapter = load_fixture(tmp / "clinic")
task = DbTaskProvider().get(a.task)
persona = DbPersonaProvider().get(task.dashboard, task.role, a.level) if a.condition != "C1" else None
llm = make_mock_llm() if get_settings().llm_provider == "mock" else LLMClient()
print(f"LLM provider: {llm.provider.name} ({llm.model})" + ("  <- DEV MOCK POLICY, not a language model" if llm.provider.name == "mock" else ""))
pw = PlaywrightManager(headless=not a.headed).start()
rid = f"demo-{a.task}-{a.condition}-{a.level}"
with session_scope() as s:
    s.merge(Run(run_id=rid, dashboard=task.dashboard, role=task.role, task_id=task.task_id, condition=a.condition,
                literacy_level=a.level))
rm = ResetManager(pw)
reset = rm.reset(adapter, role=task.role, run_id=rid)
provider = PersonaEngine(default_config(), persona.literacy, persona.digital_skill) if a.condition == "C3" else FullObservationProvider()
res = PersonaAgent(llm, provider, a.condition, persona).run(reset.page, task, rid)
out = OutcomeChecker().check(task, reset.page, adapter=adapter)
print(f"\nTask: {task.description}\nCondition: {a.condition} {a.level or ''}   initial_state_hash={reset.initial_state_hash[:16]}...")
for t in res.trace:
    print(f"  step {t.step:2d} {t.action:<12} target={t.target_text!r:<24} effects={t.effects} -> {t.screenshot_path}")
print(f"\ntermination={res.termination_reason} steps={res.steps} backtracks={res.backtracks} abandoned={res.abandoned} tokens={res.total_tokens}")
print(f"OUTCOME: success={out.success} ({out.verification_method}) evidence={out.evidence}")
print(f"screenshots under: {get_settings().artifacts_dir}/runs/{rid}/")
rm.close()
pw.close()
adapter.stop()
