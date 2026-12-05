"""Human evaluation of generated outputs (rubric D6): blind rating sheets, inter-rater agreement, LLM-judge check.

Workflow
  1. make_sheets(): sample generated outputs (agent issue reports from the database + optional extra files from teammates:
     UX-agent findings, recommendations, judge verdicts) and write ONE blank sheet per rater in a different random order.
     The key file (judge verdicts, models, source ids) stays with the organiser and is NEVER given to raters.
  2. Raters fill `valid` (1 = correct/grounded, 0 = not) and `quality` (1-3) independently.
  3. agreement(): Cohen's kappa for `valid`, quadratic-weighted kappa for `quality`, percent agreement.
  4. judge_vs_humans(): an LLM judge's verdicts are compared with the human consensus (items where both raters agree).
Nothing here fabricates ratings: empty cells are reported as missing.
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from app.database.connection import session_scope
from app.database.models import Finding, Run, TraceStepRow
from app.services.evaluation.labels import cohen_kappa, weighted_kappa

SHEET_COLUMNS = ["item_id", "source", "task", "text", "evidence", "valid", "quality", "note"]


def sample_agent_reports(n: int, seed: int = 1) -> list[dict]:
    """Explicit `report_issue` texts written by the agent (generated text) with the trace evidence they refer to."""
    items = []
    with session_scope() as s:
        rows = (s.query(TraceStepRow, Run).join(Run, TraceStepRow.run_id == Run.run_id)
                .filter(TraceStepRow.reported_issue.isnot(None), Run.status == "completed").all())
        for st, r in rows:
            items.append({"item_id": f"rep-{st.run_id[:10]}-{st.step_number}", "source": "agent_report", "task": r.task_id,
                          "text": st.reported_issue, "evidence": f"{r.dashboard} {st.page_url} screenshot={st.screenshot_path}",
                          "key": {"run_id": st.run_id, "step": st.step_number, "condition": r.condition, "model": r.llm_model}})
    random.Random(seed).shuffle(items)
    return items[:n]


def load_extra(path: str | Path) -> list[dict]:
    """JSON list of {item_id, source, task, text, evidence, judge_valid?}. judge_valid goes to the key, not to the raters."""
    out = []
    for it in json.loads(Path(path).read_text(encoding="utf-8")):
        out.append({"item_id": it["item_id"], "source": it.get("source", "extra"), "task": it.get("task", ""), "text": it["text"],
                    "evidence": it.get("evidence", ""), "key": {"judge_valid": it.get("judge_valid")}})
    return out


def make_sheets(items: list[dict], out_dir: str | Path, raters: tuple[str, ...] = ("rater_a", "rater_b"), seed: int = 7) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for i, rater in enumerate(raters):
        order = list(items)
        random.Random(seed + i).shuffle(order)               # different order per rater
        with (out / f"{rater}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
            w.writeheader()
            for it in order:
                w.writerow({**{k: it[k] for k in ("item_id", "source", "task", "text", "evidence")}, "valid": "", "quality": "", "note": ""})
    (out / "KEY_do_not_share.json").write_text(json.dumps({it["item_id"]: it["key"] for it in items}, indent=2), encoding="utf-8")
    (out / "INSTRUCTIONS.md").write_text(
        "# Rating instructions\nRate every row independently; do not talk to the other rater until both sheets are returned.\n\n"
        "* `valid`: 1 if the text is correct and supported by the evidence (what the page/screenshot really shows); 0 if it is wrong, invented or unsupported.\n"
        "* `quality`: 1 = useless or misleading, 2 = partly useful, 3 = specific, correct and useful to a developer.\n"
        "* `note`: optional reason.\nLeave a cell empty only if you genuinely cannot judge the item.\n", encoding="utf-8")
    return {"items": len(items), "sheets": [f"{r}.csv" for r in raters]}


def read_sheet(path: str | Path) -> dict[str, dict]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return {r["item_id"]: r for r in csv.DictReader(f)}


def _pairs(a: dict, b: dict, col: str, cast):
    common = sorted(set(a) & set(b))
    x = [(i, cast(a[i][col])) for i in common if str(a[i].get(col, "")).strip() != "" and str(b[i].get(col, "")).strip() != ""]
    return [i for i, _ in x], [v for _, v in x], [cast(b[i][col]) for i, _ in x]


def agreement(sheet_a: str | Path, sheet_b: str | Path) -> dict:
    a, b = read_sheet(sheet_a), read_sheet(sheet_b)
    ids, va, vb = _pairs(a, b, "valid", lambda v: str(int(float(v))))
    out = {"items_in_both": len(set(a) & set(b)), "valid": None, "quality": None}
    if ids:
        out["valid"] = cohen_kappa(va, vb)
    ids_q, qa, qb = _pairs(a, b, "quality", lambda v: int(float(v)))
    if ids_q:
        out["quality"] = weighted_kappa(qa, qb, [1, 2, 3])
    out["missing_ratings"] = sum(1 for s in (a, b) for r in s.values() if str(r.get("valid", "")).strip() == "")
    return out


def judge_vs_humans(key_path: str | Path, sheet_a: str | Path, sheet_b: str | Path) -> dict:
    """Accuracy and kappa of an LLM judge against the human CONSENSUS (items where both raters gave the same `valid`)."""
    key = json.loads(Path(key_path).read_text(encoding="utf-8"))
    a, b = read_sheet(sheet_a), read_sheet(sheet_b)
    judge, human, skipped = [], [], 0
    for i, k in key.items():
        jv = k.get("judge_valid")
        va, vb = str(a.get(i, {}).get("valid", "")).strip(), str(b.get(i, {}).get("valid", "")).strip()
        if jv is None or not va or not vb or va != vb:
            skipped += 1
            continue
        judge.append(str(int(bool(jv))))
        human.append(str(int(float(va))))
    if not judge:
        return {"n": 0, "note": "no items with a judge verdict and a human consensus"}
    r = cohen_kappa(judge, human)
    r.update(accuracy=sum(x == y for x, y in zip(judge, human)) / len(judge), skipped_no_consensus_or_verdict=skipped)
    return r
