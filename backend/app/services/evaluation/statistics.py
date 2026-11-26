"""Paired statistics (A8): Wilcoxon signed-rank per task and across tasks, H2 low-vs-high analysis.

Tests are only reported when the data supports them; otherwise the row says why not (never forced).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats

from app.services.evaluation.metrics import _path, match_findings, agent_only

METRICS = ["success", "steps", "backtracks", "abandoned", "efficiency", "cost", "latency"]

# (label, config_A, config_B): which pairs are compared. C2 vs C3 is the KEY comparison (isolates enforcement).
COMPARISONS = [
    ("C1 vs C2", "C1", "C2-low"), ("C1 vs C2", "C1", "C2-high"),
    ("C1 vs C3", "C1", "C3-low"), ("C1 vs C3", "C1", "C3-high"),
    ("C2 vs C3 (key)", "C2-low", "C3-low"), ("C2 vs C3 (key)", "C2-high", "C3-high"),
]


def wilcoxon(a: np.ndarray, b: np.ndarray) -> dict:
    """Paired Wilcoxon signed-rank. Returns statistic, p, n_pairs, effect direction, and a note if not computable."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = ~(np.isnan(a) | np.isnan(b))
    a, b = a[ok], b[ok]
    d = b - a
    res = {"n_pairs": int(len(a)), "n_nonzero": int((d != 0).sum()), "statistic": math.nan, "p_value": math.nan,
           "median_diff": float(np.median(d)) if len(d) else math.nan, "direction": "n/a", "note": ""}
    if len(d):
        res["direction"] = "B>A" if np.median(d) > 0 else "B<A" if np.median(d) < 0 else ("B>A (mean)" if d.mean() > 0 else "B<A (mean)" if d.mean() < 0 else "no difference")
    if len(a) < 3:
        res["note"] = "not computable: fewer than 3 pairs"
        return res
    if res["n_nonzero"] == 0:
        res["note"] = "not computable: all paired differences are zero"
        return res
    try:
        r = stats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided")
        res["statistic"], res["p_value"] = float(r.statistic), float(r.pvalue)
    except ValueError as exc:
        res["note"] = f"not computable: {exc}"
        return res
    nz = res["n_nonzero"]
    if nz < 6:
        res["note"] = f"limitation: only {nz} non-zero pairs; smallest attainable two-sided exact p = {2 / 2 ** nz:.3f}"
    return res


def _pair_frame(df: pd.DataFrame, ca: str, cb: str, metric: str) -> pd.DataFrame:
    """Align run values of two configurations by (dashboard, role, task, repetition)."""
    keys = ["dashboard", "role", "task_id", "repetition"]
    A = df[df["config"] == ca][keys + [metric]].rename(columns={metric: "a"})
    B = df[df["config"] == cb][keys + [metric]].rename(columns={metric: "b"})
    return A.merge(B, on=keys)


def compare_conditions(df: pd.DataFrame, metrics: list[str] = METRICS) -> pd.DataFrame:
    rows = []
    for label, ca, cb in COMPARISONS:
        for m in metrics:
            if m not in df or df[m].isna().all():
                continue
            pf = _pair_frame(df, ca, cb, m)
            if pf.empty:
                continue
            base = {"comparison": label, "A": ca, "B": cb, "metric": m}
            # per task (pairs = repetitions)
            for (dash, role, task), g in pf.groupby(["dashboard", "role", "task_id"]):
                rows.append({**base, "scope": "per_task", "dashboard": dash, "role": role, "task_id": task,
                             **wilcoxon(g["a"].values, g["b"].values)})
            # across tasks (pairs = per-task means) -> the more powerful, primary test
            tm = pf.groupby(["dashboard", "role", "task_id"])[["a", "b"]].mean().reset_index()
            rows.append({**base, "scope": "across_tasks", "dashboard": "all", "role": "all", "task_id": "all",
                         **wilcoxon(tm["a"].values, tm["b"].values)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ H2
ISSUE_GROUPS = {"jargon": ("jargon",), "icon_only": ("icon",), "hidden_control": ("hidden", "hover")}


def issue_group(issue_type: str) -> str | None:
    t = str(issue_type).lower()
    for g, keys in ISSUE_GROUPS.items():
        if any(k in t for k in keys):
            return g
    return None


def h2_run_level(df: pd.DataFrame) -> pd.DataFrame:
    """Manipulation check that needs NO planted labels: low vs high on success / abandonment / steps / backtracks."""
    rows = []
    for cond in ("C2", "C3"):
        lo, hi = df[df["config"] == f"{cond}-low"], df[df["config"] == f"{cond}-high"]
        if lo.empty or hi.empty:
            continue
        for m in ("success", "abandoned"):
            t = [[int(lo[m].sum()), int(len(lo) - lo[m].sum())], [int(hi[m].sum()), int(len(hi) - hi[m].sum())]]
            _, p = stats.fisher_exact(t)
            rows.append({"condition": cond, "metric": m, "low_rate": lo[m].mean(), "high_rate": hi[m].mean(),
                         "n_low": len(lo), "n_high": len(hi), "test": "fisher_exact", "p_value": float(p)})
        for m in ("steps", "backtracks"):
            if lo[m].nunique() + hi[m].nunique() > 2:
                p = float(stats.mannwhitneyu(lo[m], hi[m], alternative="two-sided").pvalue)
            else:
                p = math.nan
            rows.append({"condition": cond, "metric": m, "low_rate": lo[m].mean(), "high_rate": hi[m].mean(),
                         "n_low": len(lo), "n_high": len(hi), "test": "mann_whitney_u", "p_value": p})
    return pd.DataFrame(rows)


def h2_by_issue_group(df: pd.DataFrame, findings: pd.DataFrame, traces: pd.DataFrame, planted: pd.DataFrame,
                      clean_screens: pd.DataFrame) -> pd.DataFrame:
    """For jargon / icon-only / hidden-control issues and CLEAN screens: how often does an exposed low-level run show an
    effect (agent finding matched to the issue) vs a high-level run? Requires planted labels (post-freeze)."""
    rows = []
    tr = traces[["run_id", "page_url"]].copy()
    tr["page"] = tr["page_url"].map(_path)
    tr = tr.drop_duplicates(["run_id", "page"])
    fnd = agent_only(findings)
    m = match_findings(fnd, planted)
    fm = fnd.merge(m, on="finding_id")
    planted = planted.assign(group=planted["type"].map(issue_group))
    groups = [(g, planted[planted["group"] == g]) for g in ISSUE_GROUPS]
    for cond in ("C3", "C2"):
        for g, pl in groups:
            if pl.empty:
                continue
            res = {}
            for lvl in ("low", "high"):
                runs = df[df["config"] == f"{cond}-{lvl}"]
                exp = tr.merge(runs[["run_id", "role"]], on="run_id")
                n_exp = hit = 0
                for _, p in pl.iterrows():
                    e = exp[(exp["role"] == p["role"]) & (exp["page"] == _path(p["page"]))]
                    n_exp += len(e)
                    hit += e["run_id"].isin(fm[fm["issue_id"] == p["issue_id"]]["run_id"]).sum()
                res[lvl] = (int(hit), int(n_exp))
            rows.append(_h2_row(cond, g, res))
        # clean screens: any agent finding on the page = effect
        cs = {(r["role"], _path(r["page"])) for _, r in clean_screens.iterrows()}
        res = {}
        for lvl in ("low", "high"):
            runs = df[df["config"] == f"{cond}-{lvl}"]
            exp = tr.merge(runs[["run_id", "role"]], on="run_id")
            exp = exp[np.array([(r, p) in cs for r, p in zip(exp["role"], exp["page"])], dtype=bool)]
            fk = set(zip(fnd["run_id"], fnd["page"].map(_path)))
            res[lvl] = (int(sum((r, p) in fk for r, p in zip(exp["run_id"], exp["page"]))), len(exp))
        rows.append(_h2_row(cond, "clean_screens", res))
    return pd.DataFrame(rows)


def _h2_row(cond, group, res) -> dict:
    (hl, nl), (hh, nh) = res["low"], res["high"]
    p = math.nan
    if nl and nh:
        p = float(stats.fisher_exact([[hl, nl - hl], [hh, nh - hh]])[1])
    return {"condition": cond, "issue_group": group, "low_effects": hl, "low_exposures": nl,
            "low_rate": hl / nl if nl else math.nan, "high_effects": hh, "high_exposures": nh,
            "high_rate": hh / nh if nh else math.nan, "p_value_fisher": p,
            "hypothesis_expectation": "low > high" if group != "clean_screens" else "low ~ high"}
