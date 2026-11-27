"""Primary + behavioural metrics (A8). All functions take DataFrames loaded from the exported CSVs so every number
is reproducible from stored data.

PRIMARY COMPARISON COUNTS source == 'agent' FINDINGS ONLY. Axe / detector / ux_agent findings are filtered out here
and may never be merged into these numbers.
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import numpy as np
import pandas as pd

CONFIG_ORDER = ["C1", "C2-low", "C2-high", "C3-low", "C3-high"]


def add_config(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    lvl = df["literacy_level"].fillna("").astype(str)
    df["config"] = np.where(lvl == "", df["condition"], df["condition"] + "-" + lvl)
    return df


def agent_only(findings: pd.DataFrame) -> pd.DataFrame:
    return findings[findings["source"] == "agent"].copy()


def _path(p) -> str:
    return (urlparse(str(p)).path or "/").rstrip("/") or "/"


# ------------------------------------------------------------------ matching findings to planted issues
def default_matcher(f: pd.Series, p: pd.Series) -> bool:
    """A finding matches a planted issue when role and page agree and the planted element key is contained in the
    finding's element descriptor (or equal). The REAL rule must be agreed with Taha (fingerprint)."""
    if str(f.get("role", "")) != str(p.get("role", "")):
        return False
    if _path(f.get("page", "")) != _path(p.get("page", "")):
        return False
    fe, pe = str(f.get("element", "") or ""), str(p.get("element", "") or "")
    return bool(pe) and (pe == fe or pe in fe)


def match_findings(findings: pd.DataFrame, planted: pd.DataFrame,
                   matcher: Callable[[pd.Series, pd.Series], bool] = default_matcher) -> pd.DataFrame:
    """Return rows (finding_id, issue_id) for every agent finding matched to a planted issue."""
    out = []
    for _, f in agent_only(findings).iterrows():
        for _, p in planted.iterrows():
            if matcher(f, p):
                out.append({"finding_id": f["finding_id"], "issue_id": p["issue_id"]})
    return pd.DataFrame(out, columns=["finding_id", "issue_id"])


# ------------------------------------------------------------------ recall / precision / false alarm
def recall_by_config(findings: pd.DataFrame, planted: pd.DataFrame, runs: pd.DataFrame,
                     matcher=default_matcher) -> pd.DataFrame:
    """Recall = TP / (TP + FN): planted issues found by >=1 agent finding in the configuration."""
    f = agent_only(findings).merge(add_config(runs)[["run_id", "config"]], on="run_id")
    rows = []
    n_planted = len(planted)
    for cfg in [c for c in CONFIG_ORDER if c in set(add_config(runs)["config"])]:
        m = match_findings(f[f["config"] == cfg], planted, matcher)
        tp = m["issue_id"].nunique()
        rows.append({"config": cfg, "tp": tp, "fn": n_planted - tp, "planted_total": n_planted,
                     "recall": tp / n_planted if n_planted else math.nan})
    return pd.DataFrame(rows)


def precision_by_config(findings: pd.DataFrame, review: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    """Precision = valid / (valid + false_positive) over REVIEWED agent findings ('resolved' and unreviewed excluded)."""
    f = agent_only(findings).merge(add_config(runs)[["run_id", "config"]], on="run_id")
    rv = review[review["verdict"].isin(["valid", "false_positive"])]
    # latest verdict per finding wins
    rv = rv.drop_duplicates("finding_id", keep="last")[["finding_id", "verdict"]]
    m = f.merge(rv, on="finding_id")
    rows = []
    for cfg in [c for c in CONFIG_ORDER if c in set(f["config"])]:
        g = m[m["config"] == cfg]
        tp, fp = int((g["verdict"] == "valid").sum()), int((g["verdict"] == "false_positive").sum())
        rows.append({"config": cfg, "tp": tp, "fp": fp, "n_reviewed": tp + fp, "n_findings": int((f["config"] == cfg).sum()),
                     "precision": tp / (tp + fp) if tp + fp else math.nan})
    return pd.DataFrame(rows)


def false_alarm_by_config(findings: pd.DataFrame, traces: pd.DataFrame, clean_screens: pd.DataFrame,
                          review: pd.DataFrame | None, runs: pd.DataFrame, unreviewed_is_false: bool = True) -> pd.DataFrame:
    """False-alarm rate on matched clean screens = clean-screen exposures with an INCORRECT agent finding / exposures.

    An exposure is a (run, clean page) pair the agent actually visited. A finding on a clean page is incorrect unless a
    reviewer marked it valid (unreviewed findings count as incorrect when unreviewed_is_false=True)."""
    runs = add_config(runs)
    clean = {(r["role"], _path(r["page"])) for _, r in clean_screens.iterrows()}
    tr = traces[["run_id", "page_url"]].copy()
    tr["page"] = tr["page_url"].map(_path)
    tr = tr.merge(runs[["run_id", "role", "config"]], on="run_id")
    exp = tr[np.array([(r, p) in clean for r, p in zip(tr["role"], tr["page"])], dtype=bool)].drop_duplicates(["run_id", "page"])
    f = agent_only(findings).copy()
    f["page"] = f["page"].map(_path)
    verdict = {}
    if review is not None and len(review):
        verdict = review.drop_duplicates("finding_id", keep="last").set_index("finding_id")["verdict"].to_dict()
    f["verdict"] = f["finding_id"].map(verdict)
    bad = f[(f["verdict"] != "valid") if unreviewed_is_false else (f["verdict"] == "false_positive")]
    bad_keys = set(zip(bad["run_id"], bad["page"]))
    rows = []
    for cfg in [c for c in CONFIG_ORDER if c in set(runs["config"])]:
        e = exp[exp["config"] == cfg]
        fa = sum((r, p) in bad_keys for r, p in zip(e["run_id"], e["page"]))
        rows.append({"config": cfg, "exposures": len(e), "false_alarms": fa,
                     "false_alarm_rate": fa / len(e) if len(e) else math.nan})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ efficiency (navigation graph from Taha)
class NavigationGraph:
    """JSON: {"edges": [{"from": a, "to": b}], "tasks": {task_id: {"start": a, "targets": [b, ...]}}}.
    Efficiency = steps / shortest valid path length; several equally short paths are supported (count reported)."""

    def __init__(self, data: dict):
        self.adj: dict[str, set[str]] = {}
        for e in data.get("edges", []):
            self.adj.setdefault(e["from"], set()).add(e["to"])
        self.tasks = data.get("tasks", {})

    @classmethod
    def load(cls, path: str | Path | None):
        if path and Path(path).exists():
            return cls(json.loads(Path(path).read_text(encoding="utf-8")))
        return None

    def shortest(self, task_id: str) -> tuple[int | None, int]:
        t = self.tasks.get(task_id)
        if not t:
            return None, 0
        start, targets = t["start"], set(t["targets"])
        dist, ways = {start: 0}, {start: 1}
        q = deque([start])
        while q:
            u = q.popleft()
            for v in self.adj.get(u, ()):
                if v not in dist:
                    dist[v], ways[v] = dist[u] + 1, ways[u]
                    q.append(v)
                elif dist[v] == dist[u] + 1:
                    ways[v] += ways[u]
        reach = [dist[x] for x in targets if x in dist]
        if not reach:
            return None, 0
        best = min(reach)
        return best, sum(ways[x] for x in targets if dist.get(x) == best)


def add_efficiency(results: pd.DataFrame, graph: NavigationGraph | None) -> pd.DataFrame:
    df = results.copy()
    if graph is None:
        df["shortest_path"], df["efficiency"] = np.nan, np.nan      # unavailable: never invented
        return df
    sp = df["task_id"].map(lambda t: graph.shortest(t)[0])
    df["shortest_path"] = pd.to_numeric(sp)
    df["efficiency"] = df["steps"] / df["shortest_path"].replace(0, np.nan)
    return df


# ------------------------------------------------------------------ descriptive: mean +- SD over repetitions
BEHAVIOUR = ["success", "steps", "backtracks", "abandoned", "cost", "latency", "efficiency"]


def prepare_results(results: pd.DataFrame, graph: NavigationGraph | None = None) -> pd.DataFrame:
    df = add_efficiency(add_config(results), graph)
    for c in ("success", "abandoned", "judge_based"):
        if c in df:
            df[c] = df[c].map(lambda v: 1.0 if str(v).lower() in ("true", "1", "1.0") else 0.0 if str(v).lower() in ("false", "0", "0.0") else np.nan)
    for c in ("steps", "backtracks", "cost", "latency", "repetition"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def mean_sd(df: pd.DataFrame, by: list[str], metrics: list[str] = BEHAVIOUR) -> pd.DataFrame:
    """mean +- SD (sample SD, ddof=1) over the runs in each group (3 repetitions per task cell)."""
    g = df.groupby(by, dropna=False)
    parts = []
    for m in metrics:
        if m not in df or df[m].isna().all():
            continue
        s = g[m].agg(["mean", "std", "count"]).rename(columns={"mean": f"{m}_mean", "std": f"{m}_sd", "count": f"{m}_n"})
        parts.append(s)
    return pd.concat(parts, axis=1).reset_index() if parts else pd.DataFrame()
