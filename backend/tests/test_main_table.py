"""Main results table: mean +- SD across repetitions, reproducible from the CSV (rubric E3/E5)."""
import numpy as np
import pandas as pd
import pytest

from app.services.evaluation.main_table import comparisons_for, main_table, to_markdown


def results():
    rows = []
    for cfg, (cond, lvl) in {"C1": ("C1", ""), "C3-low": ("C3", "low")}.items():
        for rep in (1, 2, 3):
            for task in ("T1", "T2", "T3", "T4"):
                ok = not (cfg == "C3-low" and task == "T1") and not (cfg == "C3-low" and rep == 3 and task == "T2")
                rows.append(dict(run_id=f"{cfg}{rep}{task}", dashboard="B", role="student", task_id=task, condition=cond,
                                 literacy_level=lvl, digital_skill=lvl, repetition=rep, success=ok, steps=4 + rep, backtracks=0,
                                 abandoned=not ok, cost=0.001 * rep, latency=2.0, outcome_type="db", judge_based=False, llm_provider="x"))
    return pd.DataFrame(rows)


def test_mean_and_sd_are_over_repetitions_of_per_repetition_means():
    t = main_table(results()).set_index("config")
    c3 = t.loc["C3-low"]
    # per-repetition success over 4 tasks: rep1 0.75 (T1 fails), rep2 0.75, rep3 0.5 (T1 and T2 fail)
    per_rep = [0.75, 0.75, 0.5]
    assert c3["success_mean"] == pytest.approx(np.mean(per_rep)) and c3["success_sd"] == pytest.approx(np.std(per_rep, ddof=1))
    assert t.loc["C1"]["success_mean"] == 1.0 and t.loc["C1"]["success_sd"] == 0.0
    assert c3["repetitions"] == 3 and c3["runs"] == 12 and c3["steps_mean"] == pytest.approx(np.mean([5, 6, 7]))


def test_markdown_table_and_comparisons():
    r = results()
    md = to_markdown(main_table(r), comparisons_for(r))
    assert "| C3-low |" in md and "±" in md and "Paired Wilcoxon" in md
    assert "C1 vs C3" in md


def test_table_regenerates_identically_from_the_csv(tmp_path):
    p = tmp_path / "r.csv"
    results().to_csv(p, index=False)
    a = main_table(pd.read_csv(p)).round(9)
    b = main_table(pd.read_csv(p)).round(9)
    pd.testing.assert_frame_equal(a, b)
