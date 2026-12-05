"""Section 8 metrics: performance/reliability, error analysis, honest checklist."""
import pytest
from fastapi.testclient import TestClient

from app.database.connection import session_scope
from app.database.models import LLMCall, Run, TraceStepRow
from app.main import app
from app.services.evaluation.error_analysis import error_analysis, to_markdown
from app.services.evaluation.performance import performance_report


def seed():
    with session_scope() as s:
        def run(rid, cond, lvl, status="completed", success=True, term="finish", steps=3, abandoned=False, lat=2.0, err=None):
            s.add(Run(run_id=rid, experiment_id=None, dashboard="dashboard_b", role="student", task_id="T", condition=cond,
                      literacy_level=lvl, status=status, success=success, termination_reason=term, total_steps=steps,
                      abandoned=abandoned, total_latency=lat, total_tokens=1000, backtracks=1 if abandoned else 0,
                      outcome={"reason": "no matching row"}, error=err))
        run("r1", "C1", None); run("r2", "C2", "low"); run("r3", "C3", "low", success=False, term="forced_give_up", steps=16, abandoned=True)
        run("r4", "C3", "high", success=False, term="finish"); run("r5", "C3", "low", term="step_budget", steps=35)
        run("r6", "C1", None, status="failed", success=None, term=None, err="RuntimeError: LLM call failed: AuthenticationError 401")
        s.flush()
        for i, (rid, lat) in enumerate([("r1", 1000), ("r1", 3000), ("r2", 5000), ("r3", 9000), ("r4", 2000)]):
            s.add(LLMCall(run_id=rid, component="persona_agent", provider="openai", model="m", input_tokens=10, output_tokens=5,
                          tokens_source="provider", latency_ms=lat, status="ok"))
        s.add(LLMCall(run_id="r2", component="persona_agent", provider="openai", model="m", input_tokens=10, output_tokens=5,
                      tokens_source="estimated", latency_ms=4000, status="ok"))          # recovered provider reply
        for e in ("Error code: 429 - rate limit reached", "Error code: 401 invalid_api_key", "400 tool_use_failed generation"):
            s.add(LLMCall(run_id="r6", component="persona_agent", provider="openai", model="m", status="error", error=e))
        steps = [("r1", 1, "click", True, 1), ("r1", 2, "click", True, 1), ("r2", 1, "hover", False, 1), ("r2", 2, "click", True, 2),
                 ("r3", 1, "click", True, 1)]
        for rid, n, act, ok, att in steps:
            s.add(TraceStepRow(run_id=rid, condition="C1", step_number=n, action=act, target_text="Save",
                               validation={"valid": True, "attempts": att, "errors": ["bad json"] if att > 1 else []},
                               execution={"ok": ok, "message": "hover has no effect here" if not ok else "ok"},
                               effects=[] if ok else ["failed"]))
        s.add(TraceStepRow(run_id="r3", condition="C3", step_number=2, action="give_up", validation={"valid": True, "forced": True, "attempts": 0},
                           execution={"ok": True}, effects=["abandon", "forced"]))


def test_performance_metrics(db):
    seed()
    rep = performance_report()
    o = rep["overall"]
    assert o["requests"] == 9 and o["errors"] == 3 and o["failure_rate"] == pytest.approx(3 / 9)
    assert o["latency_ms_median"] == 3500 and o["latency_ms_p95"] == pytest.approx(8000)            # sorted ok calls 1,2,3,4,5,9 s: p95 = 5 s + 0.75 * 4 s
    assert o["cost_per_request_usd"] is None and o["cost_status"] == "price_not_configured"          # never guessed
    assert o["recovered_provider_replies"] == 1
    assert o["tool_call_success_rate"] == pytest.approx(4 / 5) and o["retry_fallback_rate"] == pytest.approx(1 / 5)
    assert o["first_reply_valid_rate"] == pytest.approx(4 / 5) and o["forced_steps"] == 1
    c3 = rep["by_config"]["C3-low"]
    assert c3["runs"] == 2 and c3["success_rate"] == 0.5 and c3["abandonment_rate"] == 0.5
    assert rep["by_config"]["C1"]["success_rate"] == 1.0 and rep["by_config"]["C1"]["steps_per_task_mean"] == 3


def test_error_analysis_groups_causes_and_requires_ten(db):
    seed()
    rep = error_analysis()
    causes = {g["cause"]: g for g in rep["causes"]}
    for k in ("patience_budget_forced_give_up", "step_budget_exhausted_without_finish", "finished_but_end_state_not_reached",
              "rate_limit_429", "invalid_api_key_401", "provider_tool_use_failed_400", "run_failed_infrastructure",
              "action_failed", "invalid_first_reply_retried"):
        assert k in causes, k
        assert causes[k]["planned_action"] and causes[k]["examples"][0]["run_id"]
    assert causes["rate_limit_429"]["layer"] == "infrastructure" and causes["patience_budget_forced_give_up"]["layer"] == "agent"
    assert rep["total_failure_examples"] == 9 + 0 and rep["meets_min_examples"] is False          # 9 < 10: honestly reported
    assert rep["agent_layer_examples"] + rep["infrastructure_layer_examples"] == rep["total_failure_examples"]
    assert "Required minimum: 10 -> NOT met" in to_markdown(rep)
    assert causes["action_failed"]["examples"][0]["step"] == 1


def test_summary_endpoint_checklist_is_evidence_based(db, monkeypatch):
    from app.core.config import reset_settings_cache
    monkeypatch.setenv("LLM_MODEL", "model-without-a-price")
    reset_settings_cache()
    seed()
    from app.api.routes import evaluation as ev
    monkeypatch.setattr(ev, "is_frozen", lambda v: False)      # independent of the real freeze file in the repo
    r = TestClient(app).get("/evaluation/summary").json()
    st = {c["id"]: c["status"] for c in r["checklist"]}
    assert st["metrics"] == "done" and st["latency"] == "done" and st["live_results"] == "done"
    assert st["baseline"] == "done"
    assert st["error_analysis"] == "pending"                 # only 9 examples
    assert st["cost"] == "pending"                           # no price configured
    assert st["frozen_config"] == "pending" and st["first_experiment"] == "pending"   # not frozen, no Dashboard A runs
    assert st["real_dashboards"] == "partial"                # only dashboard_b
    assert st["test_set"] == "pending"
    assert TestClient(app).get("/evaluation/error-analysis.md").text.startswith("# Error analysis")
    monkeypatch.setattr(ev, "is_frozen", lambda v: True)
    from app.core.ttl_cache import clear_cache
    clear_cache()                                            # the summary is cached for 30 s in the app
    st2 = {c["id"]: c["status"] for c in TestClient(app).get("/evaluation/summary").json()["checklist"]}
    assert st2["frozen_config"] == "done" and st2["first_experiment"] == "pending"      # frozen, but no Dashboard A runs yet
    monkeypatch.setenv("LLM_MODEL", "mock-model")
    reset_settings_cache()
