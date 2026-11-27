"""CSV-driven analysis pipeline: every reported number is computed from exported files (A8)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from app.services.evaluation import metrics as M
from app.services.evaluation import statistics as S
from app.services.evaluation.plots import make_plots


def _read(p) -> pd.DataFrame | None:
    return pd.read_csv(p) if p and Path(p).exists() else None


def read_traces_jsonl(path) -> pd.DataFrame | None:
    if not path or not Path(path).exists():
        return None
    return pd.DataFrame([json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()])


def run_analysis(results_csv: str, out_dir: str, *, findings_csv: str | None = None, traces_jsonl: str | None = None,
                 planted_csv: str | None = None, clean_screens_csv: str | None = None, review_csv: str | None = None,
                 nav_graph: str | None = None) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(results_csv)
    graph = M.NavigationGraph.load(nav_graph)
    df = M.prepare_results(raw, graph)
    summary: dict = {"results_csv": str(results_csv), "n_runs": int(len(df)), "unavailable": {}, "warnings": []}

    providers = sorted(set(df["llm_provider"].dropna().astype(str))) if "llm_provider" in df else []
    summary["llm_providers"] = providers
    banner = None
    if "mock" in providers:
        banner = "DEVELOPMENT DATA - produced with the MOCK LLM policy; NOT research results"
        summary["warnings"].append(banner)
    if df["judge_based"].fillna(0).sum() > 0:
        summary["warnings"].append("Some outcomes are judge-based (reported separately via the judge_based column).")

    # ---- behavioural tables: mean +- SD ----
    mean_sd_tables = {
        "by_condition": ["config"], "by_dashboard": ["dashboard", "config"], "by_role": ["role", "config"],
        "by_task": ["dashboard", "role", "task_id", "config"], "by_literacy": ["literacy_level", "config"],
        "by_digital_skill": ["digital_skill", "config"]}
    for name, by in mean_sd_tables.items():
        t = M.mean_sd(df, by)
        t.to_csv(out / f"table_mean_sd_{name}.csv", index=False)
    if graph is None:
        summary["unavailable"]["efficiency"] = "navigation graph not supplied (Taha); efficiency not computed, not invented"

    # ---- paired Wilcoxon ----
    cmp = S.compare_conditions(df)
    cmp.to_csv(out / "table_paired_wilcoxon.csv", index=False)
    summary["n_wilcoxon_rows"] = int(len(cmp))
    key = cmp[(cmp["comparison"].str.startswith("C2 vs C3")) & (cmp["scope"] == "across_tasks")]
    summary["key_comparison_C2_vs_C3"] = key[["A", "B", "metric", "n_pairs", "statistic", "p_value", "direction", "note"]].to_dict("records")

    # ---- H2 (run-level, no labels needed) ----
    h2 = S.h2_run_level(df)
    h2.to_csv(out / "table_h2_run_level.csv", index=False)

    # ---- label-dependent metrics ----
    findings, planted = _read(findings_csv), _read(planted_csv)
    review, clean = _read(review_csv), _read(clean_screens_csv)
    traces = read_traces_jsonl(traces_jsonl)
    recall = precision = false_alarm = None
    if findings is not None:
        findings = findings.copy()
        findings["source"] = findings["source"].fillna("agent")
        summary["findings_by_source"] = findings["source"].value_counts().to_dict()
        if planted is not None:
            recall = M.recall_by_config(findings, planted, df)
            recall.to_csv(out / "table_recall.csv", index=False)
        else:
            summary["unavailable"]["recall"] = "planted-issue labels not supplied (blinded until the parameter freeze)"
        if review is not None:
            precision = M.precision_by_config(findings, review, df)
            precision.to_csv(out / "table_precision.csv", index=False)
        else:
            summary["unavailable"]["precision"] = "review labels (Hasan) not supplied"
        if clean is not None and traces is not None:
            false_alarm = M.false_alarm_by_config(findings, traces, clean, review, df)
            false_alarm.to_csv(out / "table_false_alarm.csv", index=False)
        else:
            summary["unavailable"]["false_alarm_rate"] = "clean-screen list and/or traces not supplied"
        if planted is not None and clean is not None and traces is not None:
            S.h2_by_issue_group(df, findings, traces, planted, clean).to_csv(out / "table_h2_by_issue_group.csv", index=False)
        else:
            summary["unavailable"]["h2_by_issue_group"] = "needs planted labels + clean screens + traces"
    else:
        for k in ("recall", "precision", "false_alarm_rate", "h2_by_issue_group"):
            summary["unavailable"][k] = "findings.csv not supplied"

    plots = make_plots(df, out / "plots", recall=recall, precision=precision, false_alarm=false_alarm, dev_banner=banner)
    summary["plots"] = [str(p.name) for p in plots]
    summary["tables"] = sorted(p.name for p in out.glob("table_*.csv"))
    (out / "analysis_summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    return summary
