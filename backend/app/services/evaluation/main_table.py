"""The paper's main results table: mean +- SD across repetitions (seeds), per condition-level (rubric E3/E5).

For each configuration (C1, C2-low, ... ) and each repetition r the metric is first averaged over tasks; the table reports the
mean and the sample standard deviation (ddof=1) of those per-repetition values. With three repetitions the SD is an honest
description of run-to-run variation; significance tests (paired Wilcoxon, per task and across tasks) are in statistics.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.services.evaluation import metrics as M
from app.services.evaluation import statistics as S

TABLE_METRICS = ["success", "steps", "backtracks", "abandoned", "cost", "latency"]


def main_table(results: pd.DataFrame, graph: M.NavigationGraph | None = None) -> pd.DataFrame:
    df = M.prepare_results(results, graph)
    metrics = [m for m in TABLE_METRICS + ["efficiency"] if m in df and df[m].notna().any()]
    rows = []
    for cfg in [c for c in M.CONFIG_ORDER if c in set(df["config"])]:
        g = df[df["config"] == cfg]
        per_rep = g.groupby("repetition")[metrics].mean()
        row = {"config": cfg, "runs": int(len(g)), "repetitions": int(per_rep.shape[0]), "tasks": int(g["task_id"].nunique())}
        for m in metrics:
            v = per_rep[m].dropna().values
            row[f"{m}_mean"] = float(np.mean(v)) if len(v) else np.nan
            row[f"{m}_sd"] = float(np.std(v, ddof=1)) if len(v) > 1 else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


def to_markdown(table: pd.DataFrame, comparisons: pd.DataFrame | None = None) -> str:
    def cell(r, m, d=2, pct=False):
        if f"{m}_mean" not in r or pd.isna(r[f"{m}_mean"]):
            return "n/a"
        mean, sd = r[f"{m}_mean"], r[f"{m}_sd"]
        f = (lambda x: f"{x * 100:.0f}%") if pct else (lambda x: f"{x:.{d}f}")
        return f"{f(mean)} ± {f(sd)}" if not pd.isna(sd) else f(mean)
    out = ["| Config | Runs | Reps | Task success | Steps | Back-tracks | Abandoned | Cost / run (USD) | Latency (s) |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in table.iterrows():
        out.append(f"| {r['config']} | {r['runs']} | {r['repetitions']} | {cell(r, 'success', pct=True)} | {cell(r, 'steps', 1)} | {cell(r, 'backtracks', 2)} | "
                   f"{cell(r, 'abandoned', pct=True)} | {cell(r, 'cost', 5)} | {cell(r, 'latency', 1)} |")
    if comparisons is not None and len(comparisons):
        key = comparisons[(comparisons["scope"] == "across_tasks") & comparisons["metric"].isin(["success", "steps"])]
        out += ["", "Paired Wilcoxon signed-rank tests across tasks (pairs = per-task means):", "",
                "| Comparison | A | B | Metric | Pairs | Statistic | p | Direction | Note |", "|---|---|---|---|---|---|---|---|---|"]
        for _, r in key.iterrows():
            p = "n/a" if pd.isna(r["p_value"]) else f"{r['p_value']:.3f}"
            st = "n/a" if pd.isna(r["statistic"]) else f"{r['statistic']:.1f}"
            out.append(f"| {r['comparison']} | {r['A']} | {r['B']} | {r['metric']} | {r['n_pairs']} | {st} | {p} | {r['direction']} | {r['note']} |")
    return "\n".join(out)


def comparisons_for(results: pd.DataFrame, graph: M.NavigationGraph | None = None) -> pd.DataFrame:
    return S.compare_conditions(M.prepare_results(results, graph), ["success", "steps"])
