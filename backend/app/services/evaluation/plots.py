"""Research plots (A8 11.7). Okabe-Ito colour-blind-safe palette, labelled axes with units, titles and legends.
Bars show mean over runs; error bars are the SD of the per-task-cell means (across the task cells)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from app.services.evaluation.metrics import CONFIG_ORDER  # noqa: E402

PALETTE = {"C1": "#999999", "C2-low": "#E69F00", "C2-high": "#F0E442", "C3-low": "#0072B2", "C3-high": "#56B4E9"}


def _banner(fig, dev_banner: str | None):
    if dev_banner:
        fig.text(0.5, 0.01, dev_banner, ha="center", color="#b00020", fontsize=8)


def _bar(ax, df: pd.DataFrame, metric: str, ylabel: str, title: str):
    cfgs = [c for c in CONFIG_ORDER if c in set(df["config"])]
    cell = df.groupby(["config", "task_id", "dashboard", "role"])[metric].mean().reset_index()
    means = [df[df["config"] == c][metric].mean() for c in cfgs]
    sds = [cell[cell["config"] == c][metric].std(ddof=1) if (cell["config"] == c).sum() > 1 else 0 for c in cfgs]
    sds = [0 if (s != s) else s for s in sds]
    ax.bar(cfgs, means, yerr=sds, capsize=4, color=[PALETTE[c] for c in cfgs], edgecolor="black", linewidth=0.6)
    ax.set_ylabel(ylabel)
    ax.set_xlabel("Condition-level")
    ax.set_title(title, fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)


def _save(fig, out: Path, name: str, dev_banner) -> Path:
    _banner(fig, dev_banner)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    p = out / name
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p


def _metric_plot(df, metric, ylabel, title, out, name, dev_banner, ylim=None):
    fig, ax = plt.subplots(figsize=(6, 4))
    _bar(ax, df, metric, ylabel, title)
    if ylim:
        ax.set_ylim(*ylim)
    return _save(fig, out, name, dev_banner)


def _two_panel(df, m1, l1, m2, l2, title, out, name, dev_banner):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    _bar(axes[0], df, m1, l1, f"{title}: {m1}")
    _bar(axes[1], df, m2, l2, f"{title}: {m2}")
    return _save(fig, out, name, dev_banner)


def make_plots(results: pd.DataFrame, out_dir: str | Path, *, recall: pd.DataFrame | None = None,
               precision: pd.DataFrame | None = None, false_alarm: pd.DataFrame | None = None,
               dev_banner: str | None = None) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    made = [_metric_plot(results, "success", "Task success rate (0-1)", "Task success by condition", out,
                         "01_task_success_by_condition.png", dev_banner, (0, 1.05))]
    for frame, col, label, fname in ((recall, "recall", "Recall on planted issues (0-1)", "02_recall_by_condition.png"),
                                     (precision, "precision", "Precision (valid / reviewed, 0-1)", "03_precision_by_condition.png"),
                                     (false_alarm, "false_alarm_rate", "False-alarm rate on clean screens (0-1)", "04_false_alarm_by_condition.png")):
        if frame is None or frame.empty or frame[col].isna().all():
            continue                       # unavailable (needs planted labels / review labels): no plot is invented
        fig, ax = plt.subplots(figsize=(6, 4))
        cf = [c for c in CONFIG_ORDER if c in set(frame["config"])]
        vals = [frame[frame["config"] == c][col].iloc[0] for c in cf]
        ax.bar(cf, vals, color=[PALETTE[c] for c in cf], edgecolor="black", linewidth=0.6)
        ax.set_ylabel(label)
        ax.set_xlabel("Condition-level")
        ax.set_ylim(0, 1.05)
        ax.set_title(label.split(" (")[0] + " by condition (agent-found findings only)", fontsize=10)
        ax.grid(axis="y", alpha=0.3)
        made.append(_save(fig, out, fname, dev_banner))
    # 5. low vs high (C2 vs C3): success and abandonment
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, m, lab in ((axes[0], "success", "Task success rate (0-1)"), (axes[1], "abandoned", "Abandonment rate (0-1)")):
        w = 0.35
        for i, cond in enumerate(("C2", "C3")):
            lo = results[results["config"] == f"{cond}-low"][m].mean()
            hi = results[results["config"] == f"{cond}-high"][m].mean()
            ax.bar(np.array([0, 1]) + (i - 0.5) * w, [lo, hi], w, label=cond,
                   color=PALETTE[f"{cond}-low"] if cond == "C3" else PALETTE["C2-low"], edgecolor="black", linewidth=0.6)
        ax.set_xticks([0, 1], ["low level", "high level"])
        ax.set_ylabel(lab)
        ax.set_ylim(0, 1.05)
        ax.set_title(f"Low vs high persona: {m}", fontsize=10)
        ax.legend(title="Condition")
        ax.grid(axis="y", alpha=0.3)
    made.append(_save(fig, out, "05_low_vs_high_persona.png", dev_banner))
    made.append(_two_panel(results, "steps", "Steps per run (count)", "backtracks", "Back-tracks per run (count)",
                           "Behaviour", out, "06_steps_backtracks_by_condition.png", dev_banner))
    made.append(_two_panel(results, "cost", "Cost per run (USD)", "latency", "Wall-clock latency per run (s)",
                           "Cost / latency", out, "07_cost_latency_by_condition.png", dev_banner))
    return made
