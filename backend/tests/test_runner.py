"""A6: matrix, randomisation, reset-before-every-run, resumability, duplicates, CSV."""
import csv
import io
from collections import Counter

import pytest

from app.database.connection import session_scope
from app.database.models import Run, TraceStepRow
from app.schemas.run import RunMatrixConfig
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.dashboards.fixture_loader import fixture_matrix, load_fixture, make_mock_llm
from app.services.experiments import scheduler
from app.services.experiments.exporter import COLUMNS, results_csv_text, results_rows, write_results_csv
from app.services.experiments.randomizer import build_ordered_runs, generate_run_specs
from app.services.experiments.runner import ExperimentRunner
from app.services.persona_engine.config import default_config
from app.services.persona_engine.freeze import ConfigNotFrozen


def primary_cfg(seed=7):
    tasks = {f"{d}/{r}": [f"{d}-{r}-T{i}" for i in range(1, 6)] for d in ("A", "B") for r in ("r1", "r2")}
    return RunMatrixConfig(name="primary", seed=seed, dashboards=["A", "B"], roles={"A": ["r1", "r2"], "B": ["r1", "r2"]},
                           tasks=tasks)


def test_run_matrix_is_300_runs_with_correct_structure():
    specs = generate_run_specs(primary_cfg())
    assert len(specs) == 300 == 2 * 2 * 5 * 5 * 3
    assert len({s.run_key for s in specs}) == 300
    c = Counter((s.condition, s.level) for s in specs)
    assert c == {("C1", None): 60, ("C2", "low"): 60, ("C2", "high"): 60, ("C3", "low"): 60, ("C3", "high"): 60}
    assert {s.repetition for s in specs} == {1, 2, 3}


def test_randomisation_is_seeded_reproducible_and_interleaved():
    a, b = build_ordered_runs(primary_cfg(7)), build_ordered_runs(primary_cfg(7))
    assert [s.run_key for s in a] == [s.run_key for s in b]
    assert [s.run_key for s in a] != [s.run_key for s in build_ordered_runs(primary_cfg(8))]
    assert [s.order_index for s in a] == list(range(300))
    first60 = {s.condition for s in a[:60]}
    assert first60 == {"C1", "C2", "C3"}                       # not all C1 first


def test_experiment_creation_is_idempotent_and_stores_seed(db):
    cfg = primary_cfg()
    e1 = scheduler.create_experiment(cfg)
    e2 = scheduler.create_experiment(cfg)
    assert e1 == e2
    with session_scope() as s:
        assert s.query(Run).count() == 300
        from app.database.models import Experiment
        e = s.get(Experiment, e1)
        assert e.seed == 7 and e.config["seed"] == 7
    # order reconstructable from stored config + seed
    with session_scope() as s:
        db_order = [r.run_key for r in s.query(Run).order_by(Run.order_index)]
    assert db_order == [x.run_key for x in build_ordered_runs(RunMatrixConfig(**{k: v for k, v in e.config.items() if k != "pilot_limit"}))]


def test_full_experiment_requires_frozen_config(tmp_path, db):
    with pytest.raises(ConfigNotFrozen):
        ExperimentRunner(pw=None, llm=None, config_dir=tmp_path)           # not frozen, not allowed


@pytest.fixture()
def rig(tmp_path, db):
    pw = PlaywrightManager().start()
    adapter = load_fixture(tmp_path / "c")
    runner = ExperimentRunner(pw, make_mock_llm(), allow_unfrozen_config=True, config_dir=tmp_path / "cfg")
    resets = []
    orig = runner.reset_manager.reset
    def spy(*a, **k):
        resets.append(a[0]); return orig(*a, **k)
    runner.reset_manager.reset = spy
    yield runner, adapter, resets
    runner.reset_manager.close(); pw.close(); adapter.stop()


@pytest.mark.browser
@pytest.mark.slow
def test_pilot_of_ten_runs_resets_each_time_exports_csv_and_is_not_rerun(rig, tmp_path):
    runner, adapter, resets = rig
    eid = scheduler.create_experiment(fixture_matrix(), pilot=True, limit=10, llm_provider="mock", llm_model="mock-model")
    summary = runner.run(eid)
    assert summary["counts"] == {"completed": 10}
    assert len(resets) == 10                                                # reset before EVERY run
    rows = results_rows(eid)
    assert len(rows) == 10 and all(r["initial_state_hash"] for r in rows)
    assert len({r["initial_state_hash"] for r in rows if r["dashboard"] == "synthetic_clinic" and r["role"] == "patient"}) == 1
    assert all(r["outcome_type"] and r["success"] is not None and r["llm_provider"] == "mock" for r in rows)
    p = write_results_csv(eid, tmp_path / "out" / "results.csv")
    rd = list(csv.DictReader(p.open(encoding="utf-8")))
    assert list(rd[0].keys()) == COLUMNS and len(rd) == 10
    assert results_csv_text(eid).splitlines() == p.read_text(encoding="utf-8").splitlines()   # CSV reproducible from DB
    n_calls = len(resets)
    runner.run(eid)                                                          # nothing pending -> no duplicate work
    assert len(resets) == n_calls
    with session_scope() as s:
        assert s.query(Run).filter_by(experiment_id=eid, status="completed").count() == 10


class Crash(BaseException):
    """Simulates a hard process crash (not caught by the runner's Exception handler)."""


@pytest.mark.browser
@pytest.mark.slow
def test_resumable_after_crash_without_rerunning_completed_runs(rig):
    runner, adapter, resets = rig
    eid = scheduler.create_experiment(fixture_matrix(), pilot=True, limit=6, llm_provider="mock", llm_model="mock-model")
    state = {"n": 0}
    def boom(run):
        state["n"] += 1
        if state["n"] == 3:
            raise Crash()
    runner.after_agent_hook = boom
    with pytest.raises(Crash):
        runner.run(eid)
    c = scheduler.counts(eid)
    assert c == {"completed": 2, "running": 1, "pending": 3}                  # crashed run left 'running'
    with session_scope() as s:
        done_before = {r.run_id: r.completed_at for r in s.query(Run).filter_by(status="completed")}
        crashed = s.query(Run).filter_by(status="running").one().run_id
        assert s.query(TraceStepRow).filter_by(run_id=crashed).count() > 0    # partial trace exists
    runner.after_agent_hook = None
    n_resets = len(resets)
    summary = runner.run(eid)
    assert summary["recovered_running"] == 1 and summary["counts"] == {"completed": 6}
    assert len(resets) - n_resets == 4                                        # only crashed + 3 pending re-executed
    with session_scope() as s:
        for rid, t in done_before.items():
            assert s.get(Run, rid).completed_at == t                          # completed runs untouched
        steps = s.query(TraceStepRow).filter_by(run_id=crashed).all()
        assert len({x.step_number for x in steps}) == len(steps)             # partial trace was wiped, not duplicated


@pytest.mark.browser
def test_failed_run_is_retried_then_marked_failed_and_never_completed(rig):
    runner, adapter, resets = rig
    eid = scheduler.create_experiment(fixture_matrix(repetitions=1), pilot=True, limit=1)
    def always_fail(*a, **k):
        raise RuntimeError("dashboard down")
    runner.reset_manager.reset = always_fail
    runner.run(eid)
    with session_scope() as s:
        r = s.query(Run).filter_by(experiment_id=eid).first()
        assert r.status == "failed" and r.attempts == 2 and r.success is None and "dashboard down" in r.error
    assert results_rows(eid) == []                                            # incomplete runs never exported


def test_cost_cap_stops_the_experiment_cleanly_and_it_stays_resumable(db, tmp_path, monkeypatch):
    """Spend guard: with a small prepaid credit the runner must stop before starting another run."""
    from app.core.config import reset_settings_cache
    from app.database.models import LLMCall
    monkeypatch.setenv("EXPERIMENT_COST_CAP_USD", "0.5")
    reset_settings_cache()
    try:
        eid = scheduler.create_experiment(fixture_matrix(repetitions=1), pilot=True, limit=3)
        with session_scope() as s:
            first = s.query(Run).filter_by(experiment_id=eid).first().run_id
            s.add(LLMCall(run_id=first, component="persona_agent", provider="openai", model="m", status="ok", cost_usd=0.75))
        runner = ExperimentRunner(pw=None, llm=None, allow_unfrozen_config=True, config_dir=tmp_path)
        summary = runner.run(eid)
        assert summary["executed"] == 0 and summary["stopped_by_cost_cap"] is True and summary["spent_usd"] == 0.75
        assert summary["counts"] == {"pending": 3}                      # nothing started, still resumable
        with session_scope() as s:
            from app.database.models import Experiment
            assert s.get(Experiment, eid).status == "partial"
    finally:
        monkeypatch.delenv("EXPERIMENT_COST_CAP_USD", raising=False)
        reset_settings_cache()
