"""A3 + conditions C1/C2/C3 against the SYNTHETIC fixture with the DEV mock policy (not a real LLM)."""
import json

import pytest

from app.database.connection import session_scope
from app.database.models import Finding, Run, TraceStepRow
from app.schemas.persona import PersonaSpec
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.dashboards.fixture_loader import load_fixture, make_mock_llm
from app.services.dashboards.synthetic_clinic import fixture_tasks
from app.services.llm.client import LLMClient
from app.services.llm.providers.mock import MockProvider
from app.services.outcome_checker.checker import OutcomeChecker
from app.services.persona_agents.persona_agent import PersonaAgent
from app.services.persona_agents.prompts import build_system_prompt, build_user_message
from app.services.persona_engine.config import default_config
from app.services.persona_engine.engine import FullObservationProvider, PersonaEngine
from app.services.reset.reset_manager import ResetManager
from app.schemas.observation import ConstrainedObservation

pytestmark = pytest.mark.browser
TASKS = {t.task_id: t for t in fixture_tasks()}
CFG = default_config()


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    pw = PlaywrightManager().start()
    yield tmp_path_factory.mktemp("clinic"), pw
    pw.close()


@pytest.fixture()
def world(env, db):
    work, pw = env
    adapter = load_fixture(work)
    rm = ResetManager(pw)
    yield adapter, pw, rm
    rm.close()
    adapter.stop()


def persona(role, level):
    return PersonaSpec(role=role, literacy=level, digital_skill=level, narrative="synthetic", constraints=["c"],
                       confirmed_by_owner=True)


def run_cond(world, task_id, condition, level=None, llm=None):
    adapter, pw, rm = world
    task = TASKS[task_id]
    rid = f"{task_id}-{condition}-{level}"
    with session_scope() as s:
        s.add(Run(run_id=rid, dashboard=task.dashboard, role=task.role, task_id=task_id, condition=condition,
                  literacy_level=level))
    reset = rm.reset(adapter, role=task.role, run_id=rid)
    p = persona(task.role, level) if level else None
    provider = PersonaEngine(CFG, level, level) if condition == "C3" else FullObservationProvider()
    res = PersonaAgent(llm or make_mock_llm(), provider, condition, p).run(reset.page, task, rid)
    outcome = OutcomeChecker().check(task, reset.page, adapter=adapter)
    return res, outcome, rid


def test_c1_completes_dashboard_task_end_to_end_with_trace_and_screenshots(world, tmp_artifacts):
    res, outcome, rid = run_cond(world, "SYN-P1", "C1")
    assert res.termination_reason == "finish" and outcome.success and outcome.outcome_type == "db"
    assert outcome.evidence["matched_row"]["date"] == "2026-03-12"
    with session_scope() as s:
        steps = s.query(TraceStepRow).filter_by(run_id=rid).order_by(TraceStepRow.step_number).all()
        assert [x.action for x in steps] == ["click", "click", "type", "select", "click", "finish"]
        for x in steps:
            assert (tmp_artifacts / x.screenshot_path).exists()
            assert x.validation["valid"] and x.observation["elements"] and x.condition == "C1"
        assert (tmp_artifacts / steps[0].screenshot_before_path).exists()      # outlined target screenshot
        assert steps[0].target_descriptor and "href" in steps[0].target_descriptor


def test_c2_and_c3_prompts_identical_and_c1_has_no_persona():
    p = persona("patient", "low")
    assert build_system_prompt("C2", p) == build_system_prompt("C3", p)
    c1 = build_system_prompt("C1", None)
    assert "Literacy" not in c1 and "Role:" not in c1
    assert "Literacy level: low" in build_system_prompt("C2", p)
    obs = ConstrainedObservation(page_url="x", elements=[], text_blocks=[], step=1, budget_left=35)
    assert build_user_message(TASKS["SYN-P1"], [], obs) == build_user_message(TASKS["SYN-P1"], [], obs)


def test_c2_and_c3_send_identical_system_prompt_to_the_llm(world):
    seen = {}
    def spy(system, messages):
        seen.setdefault("system", []).append(system)
        return json.dumps({"reasoning": "x", "action": {"name": "give_up", "reason": "test"}})
    for cond in ("C2", "C3"):
        run_cond(world, "SYN-P2", cond, "low", llm=LLMClient(provider=MockProvider(handler=spy)))
    assert len(set(seen["system"])) == 1 and len(seen["system"]) == 2


def test_c3_low_gets_constrained_observation_c2_gets_normal(world):
    shown = {}
    def spy(cond):
        def h(system, messages):
            obs = json.loads(messages[-1]["content"].split("<untrusted_page_data>\n")[1].split("\n</untrusted_page_data>")[0])
            shown[cond] = obs
            return json.dumps({"reasoning": "x", "action": {"name": "give_up", "reason": "test"}})
        return h
    for cond in ("C2", "C3"):
        run_cond(world, "SYN-P2", cond, "low", llm=LLMClient(provider=MockProvider(handler=spy(cond))))
    c2 = [e["visible_text"] for e in shown["C2"]["elements"]]
    c3 = [e["visible_text"] for e in shown["C3"]["elements"]]
    assert "Profile settings" in c2 and "[icon]" in c3 and "Profile settings" not in c3
    assert "More" in c3                                     # normal visible control survives


def test_c3_low_fails_where_c2_succeeds_icon_only_control(world):
    r2, o2, _ = run_cond(world, "SYN-P3", "C2", "low")
    r3, o3, rid3 = run_cond(world, "SYN-P3", "C3", "low")
    assert o2.success and r2.termination_reason == "finish"
    assert not o3.success and r3.abandoned and r3.termination_reason == "give_up"


def test_c3_high_matches_c2_on_task_success(world):
    for cond in ("C2", "C3"):
        _, o, _ = run_cond(world, "SYN-P3", cond, "high")
        assert o.success


def test_hover_menu_needs_real_hover_high_ok_low_blocked(world):
    _, o_high, _ = run_cond(world, "SYN-D2", "C3", "high")
    r_low, o_low, _ = run_cond(world, "SYN-D2", "C3", "low")
    assert o_high.success and not o_low.success
    assert r_low.termination_reason in ("give_up", "forced_give_up")


def test_forced_give_up_when_patience_exhausted(world):
    # loop forever on a failing click: engine must force give_up("too confusing") regardless of the model
    def stubborn(system, messages):
        return json.dumps({"reasoning": "again", "action": {"name": "back"}})
    adapter, pw, rm = world
    res, o, rid = run_cond(world, "SYN-P2", "C3", "low", llm=LLMClient(provider=MockProvider(handler=stubborn)))
    assert res.termination_reason == "forced_give_up" and res.abandoned
    with session_scope() as s:
        last = s.query(TraceStepRow).filter_by(run_id=rid).order_by(TraceStepRow.step_number.desc()).first()
        assert last.action == "give_up" and last.action_input["reason"] == "too confusing"
        assert last.validation["forced"] is True
    assert res.steps <= 15 + 1


def test_invalid_output_retried_once_then_recorded_and_not_executed(world):
    calls = {"n": 0}
    def bad(system, messages):
        calls["n"] += 1
        return "not json at all"
    res, _, rid = run_cond(world, "SYN-P2", "C1", llm=LLMClient(provider=MockProvider(handler=bad)))
    assert calls["n"] == 2 and res.termination_reason == "invalid_output"
    with session_scope() as s:
        row = s.query(TraceStepRow).filter_by(run_id=rid).one()
        assert row.action == "invalid" and row.validation["attempts"] == 2 and not row.validation["valid"]


def test_invalid_then_valid_is_accepted_after_one_retry(world):
    seq = iter(["garbage", json.dumps({"reasoning": "ok", "action": {"name": "finish"}})])
    res, _, rid = run_cond(world, "SYN-P2", "C1", llm=LLMClient(provider=MockProvider(handler=lambda s, m: next(seq))))
    assert res.termination_reason == "finish"
    with session_scope() as s:
        assert s.query(TraceStepRow).filter_by(run_id=rid).one().validation["attempts"] == 2


def test_action_on_unseen_id_is_rejected_not_executed(world):
    # e999 does not exist in the observation: validation fails twice, nothing executed
    h = lambda s, m: json.dumps({"reasoning": "x", "action": {"name": "click", "id": "e999"}})
    res, _, rid = run_cond(world, "SYN-P2", "C1", llm=LLMClient(provider=MockProvider(handler=h)))
    assert res.termination_reason == "invalid_output"


def test_agent_cannot_click_element_filtered_from_c3_observation(world):
    adapter, pw, rm = world
    # In low C3 the hover-only "Lab results" link is removed. Guess its id from a FULL view and try it.
    task = TASKS["SYN-D2"]
    reset = rm.reset(adapter, role="doctor")
    from app.services.persona_agents.observation_builder import extract_raw_page
    reset.page.hover(".menu")                                  # reveal it so it gets an id, then move away
    raw = extract_raw_page(reset.page)
    hidden = next(e.id for e in raw.elements if e.hover_only)
    reset.page.mouse.move(600, 600)
    h = lambda s, m: json.dumps({"reasoning": "x", "action": {"name": "click", "id": hidden}})
    with session_scope() as s:
        s.add(Run(run_id="bypass", dashboard=task.dashboard, role="doctor", task_id=task.task_id, condition="C3"))
    res = PersonaAgent(LLMClient(provider=MockProvider(handler=h)), PersonaEngine(CFG, "low", "low"), "C3",
                       persona("doctor", "low")).run(reset.page, task, "bypass")
    assert res.termination_reason == "invalid_output" and "results" not in reset.page.url


def test_step_budget_35_enforced(world):
    h = lambda s, m: json.dumps({"reasoning": "x", "action": {"name": "report_issue", "description": "something odd"}})
    res, _, rid = run_cond(world, "SYN-P2", "C1", llm=LLMClient(provider=MockProvider(handler=h)))
    assert res.termination_reason == "step_budget" and res.steps == 35


def test_report_issue_is_tied_to_its_trace_step(world):
    from app.services.persona_agents.findings import extract_agent_findings
    r3, o3, rid = run_cond(world, "SYN-P3", "C3", "low")
    fs = extract_agent_findings(rid, "patient", "SYN-P3", r3.trace)
    reported = [f for f in fs if f.evidence["issue_type"] == "reported"]
    assert reported and reported[0].trace_step_number is not None and reported[0].source == "agent"
    assert all(f.trace_step_number for f in fs)


def test_successful_clean_run_has_no_findings(world):
    from app.services.persona_agents.findings import extract_agent_findings
    r, o, rid = run_cond(world, "SYN-P3", "C1")
    assert o.success and extract_agent_findings(rid, "patient", "SYN-P3", r.trace, persist=False) == []


def test_llm_calls_logged_per_run(world):
    from app.database.models import LLMCall
    r, _, rid = run_cond(world, "SYN-P3", "C1")
    with session_scope() as s:
        n = s.query(LLMCall).filter_by(run_id=rid).count()
    assert n == r.steps and r.total_tokens > 0
