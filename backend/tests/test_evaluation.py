"""A7/A8: kappa, datasets, precision/recall/false-alarm, mean/SD, Wilcoxon, H2, plots, CSV-driven analysis."""
import math

import numpy as np
import pandas as pd
import pytest

from app.services.evaluation import labels as L
from app.services.evaluation import metrics as M
from app.services.evaluation import statistics as S
from app.services.evaluation.analysis import run_analysis
from app.services.evaluation.plots import make_plots


# ---------------------------------------------------------------- kappa
def test_kappa_perfect_none_and_known_value():
    assert L.cohen_kappa(["a", "b", "a"], ["a", "b", "a"])["kappa"] == 1.0
    # po=0.7; marginals a:(35,15) b:(30,20) -> pe=0.54 -> kappa=(0.7-0.54)/0.46
    a = ["y"] * 25 + ["y"] * 10 + ["n"] * 5 + ["n"] * 10
    b = ["y"] * 25 + ["n"] * 10 + ["y"] * 5 + ["n"] * 10
    r = L.cohen_kappa(a, b)
    assert r["n"] == 50 and r["disagreements"] == 15 and r["agreement"] == pytest.approx(0.7)
    assert r["kappa"] == pytest.approx(0.16 / 0.46, abs=1e-9)


def test_kappa_chance_agreement_is_zero():
    r = L.cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"])
    assert r["kappa"] == pytest.approx(0.0)


def test_annotation_compare_and_resolve():
    first, second = {"1": "valid", "2": "valid", "3": "x"}, {"1": "valid", "2": "invalid", "3": "x"}
    c = L.compare_annotations(first, second)
    assert c["disagreement_items"] == [{"item_id": "2", "first": "valid", "second": "invalid"}]
    assert L.resolve(first, second, {"2": "valid"}) == {"1": "valid", "2": "valid", "3": "x"}
    with pytest.raises(ValueError):
        L.resolve(first, second, {})
    assert first["2"] == "valid"                       # originals preserved


def test_blank_annotation_sheet_hides_first_labels(tmp_path):
    items = [{"item_id": "a", "text": "t", "ground_truth": "success"}]
    L.annotation_template(items, tmp_path / "s.csv", ["text"], "ali")
    txt = (tmp_path / "s.csv").read_text()
    assert "success" not in txt and "ali" in txt


# ---------------------------------------------------------------- datasets on disk (synthetic, built by scripts)
@pytest.mark.parametrize("name", ["judge", "ux_critique"])
def test_committed_datasets_meet_quality_bar(name):
    from pathlib import Path
    d = Path(__file__).resolve().parents[2] / "eval" / "datasets" / name
    files = sorted(d.glob("*.json"))
    assert files, f"run scripts/build_{'judge' if name == 'judge' else 'ux'}_dataset.py first"
    for f in files:        # every committed set is honestly labelled: synthetic ones say SYNTHETIC, real ones say they are not
        ds = L.load_dataset(f)
        rep = L.validate_dataset(ds)
        assert rep["ok"], (f.name, rep)
        flagged = "SYNTHETIC" in ds.provenance.upper() and "NOT SYNTHETIC" not in ds.provenance.upper()
        assert ds.is_synthetic == flagged or (not ds.is_synthetic and "real" in ds.provenance.lower()), (f.name, ds.provenance[:120])
        assert f.with_suffix(".csv").exists()


# ---------------------------------------------------------------- fixtures for metrics
def runs_df():
    rows = []
    rid = 0
    for cfg, (cond, lvl) in {"C1": ("C1", ""), "C2-low": ("C2", "low"), "C2-high": ("C2", "high"),
                             "C3-low": ("C3", "low"), "C3-high": ("C3", "high")}.items():
        for task in ("T1", "T2", "T3", "T4"):
            for rep in (1, 2, 3):
                rid += 1
                ok = not (cfg == "C3-low" and task in ("T1", "T2"))
                rows.append(dict(run_id=f"r{rid}", experiment_id="e", dashboard="A", role="patient", task_id=task,
                                 condition=cond, literacy_level=lvl, digital_skill=lvl, repetition=rep,
                                 success=ok, steps=4 + (0 if ok else 8) + rep % 2, backtracks=0 if ok else 2,
                                 abandoned=not ok, cost=0.01, latency=1.5 + rep, initial_state_hash="h",
                                 outcome_type="url", judge_based=False, llm_provider="mock"))
    return pd.DataFrame(rows)


def test_mean_sd_over_three_runs():
    df = M.prepare_results(runs_df())
    t = M.mean_sd(df, ["config", "task_id"], ["steps"])
    row = t[(t.config == "C1") & (t.task_id == "T1")].iloc[0]
    assert row["steps_n"] == 3 and row["steps_mean"] == pytest.approx(np.mean([5, 4, 5])) and row["steps_sd"] == pytest.approx(np.std([5, 4, 5], ddof=1))


def test_wilcoxon_matches_scipy_and_handles_degenerate():
    from scipy import stats
    a, b = np.array([1, 2, 3, 4, 5, 6, 7.5]), np.array([2, 3, 5, 4, 8, 9, 7.9])
    r = S.wilcoxon(a, b)
    ref = stats.wilcoxon(a, b)
    assert r["statistic"] == pytest.approx(ref.statistic) and r["p_value"] == pytest.approx(ref.pvalue) and r["n_pairs"] == 7
    assert r["direction"] == "B>A"
    z = S.wilcoxon(np.ones(5), np.ones(5))
    assert math.isnan(z["p_value"]) and "all paired differences are zero" in z["note"]
    assert "fewer than 3" in S.wilcoxon(np.array([1.0]), np.array([2.0]))["note"]
    assert "limitation" in S.wilcoxon(np.array([1, 2, 3.0]), np.array([2, 4, 5.0]))["note"]   # tiny-n caveat


def test_compare_conditions_per_task_and_across_tasks():
    df = M.prepare_results(runs_df())
    c = S.compare_conditions(df, ["success", "steps"])
    key = c[(c.comparison == "C2 vs C3 (key)") & (c.A == "C2-low") & (c.metric == "success")]
    assert set(key.scope) == {"per_task", "across_tasks"}
    across = key[key.scope == "across_tasks"].iloc[0]
    assert across.n_pairs == 4 and across.direction == "B<A"                  # C3-low succeeds less than C2-low
    assert (key[key.scope == "per_task"].n_pairs == 3).all()


def test_h2_run_level_detects_low_vs_high_difference():
    df = M.prepare_results(runs_df())
    h = S.h2_run_level(df)
    r = h[(h.condition == "C3") & (h.metric == "success")].iloc[0]
    assert r.low_rate < r.high_rate and r.n_low == 12
    r2 = h[(h.condition == "C2") & (h.metric == "success")].iloc[0]
    assert r2.low_rate == r2.high_rate == 1.0


# ---------------------------------------------------------------- recall / precision / false alarm
def findings_df():
    return pd.DataFrame([
        dict(finding_id="f1", run_id="r1", source="agent", role="patient", page="/profile", element='a[href="/profile"]'),
        dict(finding_id="f2", run_id="r2", source="agent", role="patient", page="/consent", element="a[href='/consent']"),
        dict(finding_id="f3", run_id="r2", source="agent", role="patient", page="/clean", element="button#x"),
        dict(finding_id="f4", run_id="r2", source="axe", role="patient", page="/profile", element='a[href="/profile"]'),
        dict(finding_id="f5", run_id="r3", source="detector", role="patient", page="/consent", element="a[href='/consent']"),
    ])


def planted_df():
    return pd.DataFrame([dict(issue_id="p1", role="patient", page="/profile", element='a[href="/profile"]', type="icon_only"),
                         dict(issue_id="p2", role="patient", page="/consent", element="a[href='/consent']", type="jargon"),
                         dict(issue_id="p3", role="patient", page="/results", element="a", type="hidden_menu")])


def small_runs():
    return pd.DataFrame([dict(run_id="r1", condition="C3", literacy_level="low"),
                         dict(run_id="r2", condition="C3", literacy_level="low"),
                         dict(run_id="r3", condition="C1", literacy_level="")])


def test_recall_counts_agent_findings_only_and_never_axe_or_detector():
    r = M.recall_by_config(findings_df(), planted_df(), small_runs())
    c3 = r[r.config == "C3-low"].iloc[0]
    assert (c3.tp, c3.fn, c3.planted_total) == (2, 1, 3) and c3.recall == pytest.approx(2 / 3)
    c1 = r[r.config == "C1"].iloc[0]
    assert c1.tp == 0                      # r3's only finding is a DETECTOR finding -> must not count


def test_precision_from_review_labels():
    rev = pd.DataFrame([dict(finding_id="f1", reviewer="h", verdict="valid"), dict(finding_id="f2", reviewer="h", verdict="valid"),
                        dict(finding_id="f3", reviewer="h", verdict="false_positive"), dict(finding_id="f4", reviewer="h", verdict="false_positive")])
    p = M.precision_by_config(findings_df(), rev, small_runs())
    c3 = p[p.config == "C3-low"].iloc[0]
    assert (c3.tp, c3.fp, c3.n_reviewed) == (2, 1, 3) and c3.precision == pytest.approx(2 / 3)   # f4 (axe) excluded


def test_false_alarm_rate_on_clean_screens():
    traces = pd.DataFrame([dict(run_id="r1", page_url="http://h/clean"), dict(run_id="r2", page_url="http://h/clean"),
                           dict(run_id="r2", page_url="http://h/clean?x=1"), dict(run_id="r1", page_url="http://h/other")])
    clean = pd.DataFrame([dict(role="patient", page="/clean")])
    runs = small_runs().assign(role="patient")
    fa = M.false_alarm_by_config(findings_df(), traces, clean, None, runs)
    c3 = fa[fa.config == "C3-low"].iloc[0]
    assert c3.exposures == 2 and c3.false_alarms == 1 and c3.false_alarm_rate == 0.5     # r2 reported on clean page
    rev = pd.DataFrame([dict(finding_id="f3", reviewer="h", verdict="valid")])
    fa2 = M.false_alarm_by_config(findings_df(), traces, clean, rev, runs)
    assert fa2[fa2.config == "C3-low"].iloc[0].false_alarms == 0                       # reviewer says it was valid


def test_agent_only_filter_blocks_other_sources():
    assert set(M.agent_only(findings_df()).source) == {"agent"}


# ---------------------------------------------------------------- efficiency
def test_navigation_graph_shortest_paths_with_ties():
    g = M.NavigationGraph({"edges": [{"from": "home", "to": "a"}, {"from": "home", "to": "b"},
                                     {"from": "a", "to": "goal"}, {"from": "b", "to": "goal"}, {"from": "home", "to": "x"},
                                     {"from": "x", "to": "y"}, {"from": "y", "to": "goal"}],
                           "tasks": {"T": {"start": "home", "targets": ["goal"]}}})
    assert g.shortest("T") == (2, 2) and g.shortest("missing") == (None, 0)
    df = M.add_efficiency(pd.DataFrame([dict(task_id="T", steps=6), dict(task_id="Q", steps=3)]), g)
    assert df.efficiency.iloc[0] == 3.0 and math.isnan(df.efficiency.iloc[1])


def test_efficiency_unavailable_without_graph():
    assert M.add_efficiency(pd.DataFrame([dict(task_id="T", steps=6)]), None).efficiency.isna().all()


# ---------------------------------------------------------------- H2 by issue group + plots + pipeline
def test_h2_by_issue_group_and_clean(tmp_path):
    runs = M.prepare_results(runs_df().assign(role="patient"))
    rows = []
    for r in runs[runs.config.isin(["C3-low", "C3-high"])].itertuples():
        rows.append(dict(run_id=r.run_id, page_url="http://h/profile"))
        rows.append(dict(run_id=r.run_id, page_url="http://h/clean"))
    traces = pd.DataFrame(rows)
    fnd = pd.DataFrame([dict(finding_id=f"f{r.run_id}", run_id=r.run_id, source="agent", role="patient", page="/profile",
                             element='a[href="/profile"]') for r in runs[runs.config == "C3-low"].itertuples()])
    planted = pd.DataFrame([dict(issue_id="p1", role="patient", page="/profile", element='a[href="/profile"]', type="icon_only")])
    clean = pd.DataFrame([dict(role="patient", page="/clean")])
    h = S.h2_by_issue_group(runs, fnd, traces, planted, clean)
    icon = h[(h.condition == "C3") & (h.issue_group == "icon_only")].iloc[0]
    assert icon.low_rate == 1.0 and icon.high_rate == 0.0 and icon.low_exposures == 12
    cl = h[(h.condition == "C3") & (h.issue_group == "clean_screens")].iloc[0]
    assert cl.low_effects == 0 and cl.high_effects == 0


def test_plots_are_written(tmp_path):
    df = M.prepare_results(runs_df())
    rec = pd.DataFrame([dict(config="C1", recall=0.1), dict(config="C3-low", recall=0.5)])
    files = make_plots(df, tmp_path, recall=rec, dev_banner="DEV")
    names = {f.name for f in files}
    assert "01_task_success_by_condition.png" in names and "05_low_vs_high_persona.png" in names
    assert "02_recall_by_condition.png" in names and "03_precision_by_condition.png" not in names   # unavailable => no plot
    assert all(f.stat().st_size > 2000 for f in files)


def test_analysis_pipeline_from_csv_is_reproducible(tmp_path):
    csv = tmp_path / "results.csv"
    runs_df().to_csv(csv, index=False)
    s1 = run_analysis(str(csv), str(tmp_path / "o1"))
    s2 = run_analysis(str(csv), str(tmp_path / "o2"))
    assert s1["n_runs"] == 60 and any("MOCK" in w for w in s1["warnings"])
    assert "efficiency" in s1["unavailable"] and "recall" in s1["unavailable"]
    a = pd.read_csv(tmp_path / "o1" / "table_paired_wilcoxon.csv")
    b = pd.read_csv(tmp_path / "o2" / "table_paired_wilcoxon.csv")
    pd.testing.assert_frame_equal(a, b)
    assert (tmp_path / "o1" / "plots" / "07_cost_latency_by_condition.png").exists()
    assert s1["key_comparison_C2_vs_C3"]
