"""Evaluate Hasan's GenAI components with a real model: LLM judge (H4) and recommendation writer (H3).

Runs through the shared LLM client (every call logged). Gemini via its OpenAI-compatible endpoint:
put GROQ_API_KEY=... (or GEMINI_API_KEY=...) in .env, then
    python scripts/eval_genai.py [--provider groq|gemini] [--model ID] [--only judge|recs] [--limit 5]
Gemini's free tier allows only 20 requests per day per model, too few for the full sets; Groq's allows ~1000.
Outputs: eval/results/genai/<component>/metrics.json, rows.csv, and a blind human rating sheet for the recs.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import os
import random
import re
import statistics
import sys
import threading
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "eval" / "results" / "genai"
PROVIDERS = {  # name: (key variable, OpenAI-compatible URL, default vision model)
    "groq": ("GROQ_API_KEY", "https://api.groq.com/openai/v1", "qwen/qwen3.8-27b"),
    "gemini": ("GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-2.5-flash-lite"),
    "openrouter": ("OPENROUTER_API_KEY", "https://openrouter.ai/api/v1", "deepseek/deepseek-v4.1-flash-1017"),
}
REAL_SET = "judge_set_v1.0.0-real"
WORKERS = 6  # parallel items; the rate limiter, not this, caps the request rate
PERF_SINCE = datetime(2026, 11, 28, 16, 35)  # UTC; earlier calls waited inside client retries
FAILED_CLAIM = re.compile(r"could not|couldn't|unable|failed|not able|gave up|give up|stopped|ran out", re.I)


def _env_key(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    env = ROOT / ".env"
    for line in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        line = line.strip()
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"') or None
    return None


def _write_csv(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _perf(calls: list[dict], items: int) -> dict:
    lat = sorted(c["latency_ms"] for c in calls)
    costs = [c["cost"] for c in calls]
    return {
        "calls": len(calls), "items": items,
        "latency_ms_median": round(statistics.median(lat)) if lat else None,
        "latency_ms_p95": round(lat[min(len(lat) - 1, math.ceil(0.95 * len(lat)) - 1)]) if lat else None,
        "tokens_per_item": round(sum(c["in"] + c["out"] for c in calls) / items) if items else None,
        "cost_usd_per_item": (sum(costs) / items) if items and None not in costs else None,
    }


def _cached(name: str, items: list, key, fn) -> tuple[list, list]:
    """Runs fn on items not yet in the cache file; quota/rate-limit failures are left for the next run."""
    path = OUT / "cache" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done[row["_key"]] = row
    lock = threading.Lock()

    def run(it):
        try:
            row = fn(it)
        except RuntimeError as exc:  # provider failure (quota): not a model error, retry on the next run
            print(f"{name} {key(it)}: deferred ({str(exc)[:90]})", flush=True)
            return
        row["_key"] = key(it)
        with lock:
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            done[key(it)] = row

    with ThreadPoolExecutor(WORKERS) as pool:
        list(pool.map(run, [it for it in items if key(it) not in done]))
    missing = [key(it) for it in items if key(it) not in done]
    return [done[key(it)] for it in items if key(it) in done], missing


def _perf_db(component: str, items: int) -> dict:
    """Latency, tokens and cost from the shared call log (covers resumed runs; waits excluded: no client retries)."""
    from app.database.connection import session_scope
    from app.database.models import LLMCall
    with session_scope() as s:
        rows = s.query(LLMCall).filter(LLMCall.component == component, LLMCall.status == "ok",
                                       LLMCall.created_at >= PERF_SINCE).all()
        calls = [{"latency_ms": r.latency_ms, "in": r.input_tokens, "out": r.output_tokens, "cost": r.cost_usd}
                 for r in rows]
    return _perf(calls, items)


class ReplayProvider:
    """Answers come from a file filled offline (Claude Haiku via Claude Code subagents), not from an API.

    Unanswered requests go to replay/pending.jsonl. mode "raise" defers the item (cached components);
    mode "placeholder" returns "{}" so a loop that cannot defer (Taha's UX evaluation) records every request.
    """
    name = "claude-code-replay"

    def __init__(self, mode: str = "raise"):
        self.dir = OUT / "replay"
        (self.dir / "img").mkdir(parents=True, exist_ok=True)
        self.mode, self.lock, self.answers, self.pending = mode, threading.Lock(), {}, set()
        for f in ("answers.jsonl", "pending.jsonl"):
            path = self.dir / f
            for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
                row = json.loads(line)
                (self.answers.__setitem__(row["id"], row["text"]) if f == "answers.jsonl" else self.pending.add(row["id"]))

    def complete(self, *, system, messages, model, temperature, max_tokens, images=None):
        from app.services.llm.providers.base import ProviderResult
        import hashlib
        prompt = messages[-1]["content"]
        h = hashlib.sha256(json.dumps([system, prompt]).encode() + b"".join(images or [])).hexdigest()[:16]
        if h in self.answers:
            return ProviderResult(text=self.answers[h], model_version=model)
        with self.lock:
            if h not in self.pending:
                paths = []
                for i, img in enumerate(images or []):
                    path = self.dir / "img" / f"{h}-{i}.png"
                    path.write_bytes(img)
                    paths.append(str(path))
                with (self.dir / "pending.jsonl").open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"id": h, "system": system, "prompt": prompt, "images": paths}) + "\n")
                self.pending.add(h)
        if self.mode == "placeholder":
            return ProviderResult(text="{}", model_version=model)
        raise RuntimeError("awaiting an offline answer")


def merge_answers(batch_size: int = 20) -> int:
    """Moves replay/out/<id>.txt into answers.jsonl, then splits what is still pending into new batches."""
    d = OUT / "replay"
    pending = [json.loads(line) for line in (d / "pending.jsonl").read_text(encoding="utf-8").splitlines()]
    with (d / "answers.jsonl").open("a", encoding="utf-8") as f:
        for row in pending:
            out = d / "out" / f"{row['id']}.txt"
            if out.exists():
                f.write(json.dumps({"id": row["id"], "text": out.read_text(encoding="utf-8").strip()}) + "\n")
    left = [r for r in pending if not (d / "out" / f"{r['id']}.txt").exists()]
    (d / "pending.jsonl").write_text("".join(json.dumps(r) + "\n" for r in left), encoding="utf-8")
    rnd = 1 + max([int(p.name[1:].split("-")[0]) for p in (d / "batches").glob("r*-*.jsonl")] or [0])
    for i in range(0, len(left), batch_size):
        (d / "batches" / f"r{rnd}-{i // batch_size + 1:02d}.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in left[i:i + batch_size]), encoding="utf-8")
    print(f"merged {len(pending) - len(left)} answers; {len(left)} still pending")
    return len(left)


class Recorder:
    """Adapts the shared client to ModelFn and records latency, tokens and cost of every call."""

    def __init__(self, llm, rpm: float):
        self.llm, self.interval, self.calls = llm, 60 / rpm, []
        self.lock, self.next_slot = threading.Lock(), 0.0

    def _wait(self):  # spaces call starts across threads to stay under the free tier's requests per minute
        with self.lock:
            slot = max(time.monotonic(), self.next_slot)
            self.next_slot = slot + self.interval
        time.sleep(max(0.0, slot - time.monotonic()))

    def fn(self, component: str, system: str):
        def model(prompt: str, images: list[bytes]) -> str:
            self._wait()
            r = self.llm.complete(system=system, messages=[{"role": "user", "content": prompt}],
                                  component=component, images=images or None)
            self.calls.append({"component": component, "latency_ms": r.latency_ms, "in": r.input_tokens,
                               "out": r.output_tokens, "cost": r.cost_usd})
            return r.text
        return model


# ---------------------------------------------------------------- judge (H4)
def _final_shot(it) -> bytes:
    """Real set: the run's last after-action screenshot, i.e. the real final page (never the end-state check's output)."""
    run = it["annotation_notes"].split()[1]
    d = next(p for p in (ROOT / "artifacts" / "runs").iterdir() if p.name.startswith(run))
    return max(d.glob("step_[0-9][0-9][0-9].png")).read_bytes()


def eval_judge(rec: Recorder, limit: int | None, dataset: str = "judge_set_v0.1.0-synthetic"):
    from playwright.sync_api import sync_playwright
    from app.services.llm.structured import StructuredOutputError
    from app.services.outcome_checker.llm_judge import judge_agreement, judge_task

    items = json.loads((ROOT / f"eval/datasets/judge/{dataset}.json").read_text("utf-8"))["items"]
    items = items[:limit] if limit else items
    model = rec.fn("llm_judge_eval", "You are a careful judge.")
    pngs = []
    if dataset == REAL_SET:
        pngs = [_final_shot(it) for it in items]
    else:
      with sync_playwright() as p:  # Playwright is not thread-safe: render all screens first
        page = p.chromium.launch().new_page(viewport={"width": 640, "height": 400})
        for it in items:
            ev = it["final_state_evidence"]
            # The judge sees only the final screen, like in a real run: render the URL bar and page text.
            page.set_content(f"<div style='font:13px sans-serif;background:#ddd;padding:6px'>"
                             f"{html.escape(ev.get('final_url') or '')}</div><pre style='font:15px sans-serif;"
                             f"white-space:pre-wrap;padding:12px'>{html.escape(ev.get('page_text_excerpt') or '')}</pre>")
            pngs.append(page.screenshot(full_page=True))

    pngs = dict(zip([it["item_id"] for it in items], pngs))

    def one(it):
        png = pngs[it["item_id"]]
        task = {"description": it["task_description"], "expected_outcome": it["expected_outcome"]}
        trace = [{"step": 1, "action": "finish", "target_id": None, "reasoning": it["agent_claim"]}]
        n = [0]

        def counted(prompt, images):
            n[0] += 1
            return model(prompt, images)
        try:
            v = judge_task(task, trace, [png], counted)
            pred, reason, err = v.success, v.reason, ""
        except StructuredOutputError as exc:  # fails closed, like check_with_judge
            pred, reason, err = False, "", str(exc)[:200]
        print(f"judge {it['item_id']}: gold={it['ground_truth']} judge={pred}", flush=True)
        return {"item_id": it["item_id"], "gold": it["ground_truth"] == "success", "judge": pred,
                "self_report": not FAILED_CLAIM.search(it["agent_claim"]),
                "scenario": (f"{it['expected_outcome']['type']} task, {it['agent_claim']}" if dataset == REAL_SET
                             else it.get("annotation_notes", "").replace("scenario: ", "")),
                "outcome_type": it["expected_outcome"]["type"], "calls": n[0], "error": err, "reason": reason}

    rows, missing = _cached(f"judge{'-real' if dataset == REAL_SET else ''}-{rec.llm.model.replace('/', '_')}", items, lambda it: it["item_id"], one)
    if missing:
        return None, missing
    gold = [r["gold"] for r in rows]
    tp = sum(r["judge"] and r["gold"] for r in rows)
    metrics = {
        "dataset": dataset, "n": len(rows), "model": rec.llm.model,
        "judge": {**judge_agreement([r["judge"] for r in rows], gold),
                  "precision_success": tp / max(1, sum(r["judge"] for r in rows)),
                  "recall_success": tp / max(1, sum(gold)),
                  "schema_failures": sum(bool(r["error"]) for r in rows),
                  "retried_items": sum(r["calls"] > 1 for r in rows)},
        "baseline_agent_self_report": judge_agreement([r["self_report"] for r in rows], gold),
        "performance": (_perf([c for c in rec.calls if c["component"] == "llm_judge_eval"], len(rows)) if dataset == REAL_SET
                        else _perf_db("llm_judge_eval", len(rows))),
        "errors_by_cause": {},
    }
    for r in rows:
        if r["judge"] != r["gold"]:
            kind = "false success" if r["judge"] else "missed success"
            metrics["errors_by_cause"].setdefault(f"{kind}: {r['scenario']}", []).append(r["item_id"])
    return metrics, rows


# ---------------------------------------------------------------- recommendation writer (H3)
def rec_findings() -> list[dict]:
    """52 findings: 30 UX violations (Taha's set, with screenshots) + 22 dead/broken controls (detector set)."""
    ux = json.loads((ROOT / "eval/datasets/ux_critique/ux_critique_set_v0.1.0-synthetic.json").read_text("utf-8"))
    out = []
    for it in ux["items"]:
        if it["heuristic"] == "none":
            continue
        out.append({"finding_id": it["item_id"], "category": "usability", "role": None,
                    "page": it["source"].split("/")[-1].strip(), "element": None,
                    "evidence": f"{it['annotation_notes']} Visible text: {it['visible_page_info'][:300]}",
                    "_screenshot": ROOT / "eval" / it["screenshot_path"]})
    page = (ROOT / "eval/detector_set/controls.html").read_text("utf-8")
    for lab in json.loads((ROOT / "eval/detector_set/labels.json").read_text("utf-8")):
        if lab["kind"] not in ("dead", "broken"):
            continue
        m = re.search(rf'<(\w+)[^>]*id="{lab["id"]}"[^>]*>(.*?)</\1>', page, re.S)
        tag, text = (m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()) if m else ("control", "")
        evidence = ("Clicking it produces no visible change, no navigation and no request: the control does nothing."
                    if lab["kind"] == "dead" else "Clicking it leads to an error page or a failing request.")
        out.append({"finding_id": lab["id"], "category": "functional", "role": None, "page": "controls test page",
                    "element": f'{tag} "{text or "(no text)"}"', "evidence": evidence, "_screenshot": None})
    return out


def eval_recs(rec: Recorder, limit: int | None, rater_rec: Recorder, images: bool):
    from pydantic import Field, create_model
    from app.services.llm.structured import StructuredOutputError, ask_json
    from app.services.recommendation_writer.writer import CODE_LIKE, RUBRIC, write_recommendation

    findings = rec_findings()
    findings = findings[:limit] if limit else findings
    ours = rec.fn("recommendation_writer_eval", "You write interface-level usability fixes.")
    generic = rec.fn("recommendation_baseline_eval", "You are a helpful assistant.")
    Score = create_model("Score", **{k: (int, Field(ge=1, le=3)) for k in RUBRIC})
    Rating = create_model("Rating", A=(Score, ...), B=(Score, ...))

    rater = rater_rec.fn("recommendation_rubric_rater", "You rate usability recommendations strictly and consistently.")
    rng = random.Random(42)
    order = [rng.random() < 0.5 for _ in findings]  # A/B order fixed up front, independent of thread timing

    order = dict(zip([f["finding_id"] for f in findings], order))

    def one(f):
        a_is_ours = order[f["finding_id"]]
        shot = f["_screenshot"].read_bytes() if f["_screenshot"] and images else None
        finding = {k: v for k, v in f.items() if not k.startswith("_")}
        try:
            r = write_recommendation(finding, ours, shot)
            mine, err = f"{r.change} {r.rationale}", ""
        except StructuredOutputError as exc:
            mine, err = "", str(exc)[:200]
        base = generic(f"Suggest a fix for this problem in a web dashboard:\n{json.dumps(finding)}", [shot] if shot else [])
        a, b = (mine, base) if a_is_ours else (base, mine)
        prompt = (f"Problem found in a web dashboard:\n{json.dumps(finding)}\n\nRecommendation A:\n{a}\n\n"
                  f"Recommendation B:\n{b}\n\nScore each recommendation from 1 to 3 on every criterion:\n"
                  + "\n".join(f"- {k}: {v}" for k, v in RUBRIC.items()) + "\nAn empty recommendation scores 1 everywhere.")
        try:
            s = ask_json(rater, prompt, [], Rating)
            so, sb = (s.A, s.B) if a_is_ours else (s.B, s.A)
            scores = {f"ours_{k}": getattr(so, k) for k in RUBRIC} | {f"base_{k}": getattr(sb, k) for k in RUBRIC}
        except StructuredOutputError:
            scores = {f"{p}_{k}": None for p in ("ours", "base") for k in RUBRIC}
        print(f"recs {f['finding_id']}: ok={not err}", flush=True)
        return dict(zip(("row", "sheet", "key"), ({"finding_id": f["finding_id"], "source": "ux_set" if f["_screenshot"] else "detector_set",
                 "ours": mine, "baseline": base, "ours_code_like": bool(CODE_LIKE.search(mine)),
                 "base_code_like": bool(CODE_LIKE.search(base)), "error": err, **scores},
                {"finding_id": f["finding_id"], "evidence": f["evidence"], "recommendation_A": a,
                 "recommendation_B": b, **{f"A_{k}": "" for k in RUBRIC}, **{f"B_{k}": "" for k in RUBRIC}},
                {"finding_id": f["finding_id"], "A": "ours" if a_is_ours else "baseline"})))

    done, missing = _cached(f"recs-{rec.llm.model.replace('/', '_')}", findings, lambda f: f["finding_id"], one)
    if missing:
        return None, missing, None, None
    rows, sheet, key = ([d[k] for d in done] for k in ("row", "sheet", "key"))

    def mean(prefix, k):
        vals = [r[f"{prefix}_{k}"] for r in rows if r[f"{prefix}_{k}"] is not None]
        return round(sum(vals) / len(vals), 2) if vals else None

    total = lambda r, p: sum(r[f"{p}_{k}"] for k in RUBRIC) if r[f"ours_{next(iter(RUBRIC))}"] is not None else None
    rated = [r for r in rows if total(r, "ours") is not None]
    metrics = {
        "n": len(rows), "model": rec.llm.model, "rater": f"{rater_rec.llm.model}, blind A/B order (provisional; human ratings pending)",
        "rubric_mean": {p: {k: mean(p, k) for k in RUBRIC} for p in ("ours", "base")},
        "rubric_total_mean": {p: round(sum(total(r, p) for r in rated) / max(1, len(rated)), 2) for p in ("ours", "base")},
        "ours_wins_ties_losses": [sum(total(r, "ours") > total(r, "base") for r in rated),
                                  sum(total(r, "ours") == total(r, "base") for r in rated),
                                  sum(total(r, "ours") < total(r, "base") for r in rated)],
        "schema_valid_rate": sum(not r["error"] for r in rows) / max(1, len(rows)),
        "code_like_rate": {"ours": sum(r["ours_code_like"] for r in rows) / max(1, len(rows)),
                           "base": sum(r["base_code_like"] for r in rows) / max(1, len(rows))},
        "performance_writer": _perf_db("recommendation_writer_eval", len(rows)),
        "errors_by_cause": {},
    }
    for r in rows:
        causes = ["schema failure"] if r["error"] else [f"scored 1 on {k}" for k in RUBRIC if r[f"ours_{k}"] == 1]
        if not causes and r in rated and total(r, "ours") < total(r, "base"):
            causes = ["rated below the generic baseline"]
        for c in causes:
            metrics["errors_by_cause"].setdefault(c, []).append(r["finding_id"])
    return metrics, rows, sheet, key


# ---------------------------------------------------------------- Taha's components (T5 spec builder, T6 UX agent)
CODES = ["reading_budget", "vocabulary_filter", "icon_gating", "patience_budget"]  # gold slot order


def _spec_rules(form: dict, n_tasks: int) -> dict:
    """Keyword baseline from the annotation instructions."""
    text = f"{form.get('audience_description', '')} {form.get('extra_notes', '')}".lower()
    codes = []
    if form["comfort_with_tables"] == "low" or re.search(r"short|brief|skip long|scan", text):
        codes.append("reading_budget")
    if len(form.get("unfamiliar_terms", [])) >= 3 or "plain" in text:
        codes.append("vocabulary_filter")
    if form["comfort_with_icons"] == "low" or "icon" in text:
        codes.append("icon_gating")
    if form["error_tolerance"] == "low" or re.search(r"time|quick|detour|steps", text):
        codes.append("patience_budget")
    lit, dig = {"reading_budget", "vocabulary_filter"} & set(codes), {"icon_gating"} & set(codes)
    theme = "mixed" if lit and dig else "low_literacy" if lit else "low_digital_skill" if dig else "none"
    return {"constraints": codes, "narrative_theme": theme, "task_labels": ["confirm"] * n_tasks}


def eval_spec(rec: Recorder, limit: int | None):
    from typing import Literal
    from pydantic import BaseModel
    from app.services.llm.structured import PAGE_TEXT_RULE, StructuredOutputError, ask_json
    from app.services.persona_spec_builder.evaluation import field_accuracy

    class SpecLabels(BaseModel):
        constraints: list[Literal[tuple(CODES)]]
        narrative_theme: Literal["low_literacy", "low_digital_skill", "mixed", "none"]
        task_labels: list[Literal["confirm", "reject"]]

    guide = (ROOT / "eval/datasets/persona_spec/ANNOTATION_INSTRUCTIONS.md").read_text("utf-8").split("## Independent")[0]
    items = json.loads((ROOT / "eval/datasets/persona_spec/persona_spec_set_v0.1.0-synthetic.json").read_text("utf-8"))["items"]
    gold = {it["item_id"]: it["gold_label"] for it in items}
    forms = [json.loads(p.read_text("utf-8")) for p in sorted((ROOT / "eval/datasets/persona_spec/forms").glob("*.json"))]
    forms = forms[:limit] if limit else forms
    model = rec.fn("persona_spec_eval", "You turn an owner's description of their users into persona-spec codes.")

    def to_items(fid: str, labels: dict) -> dict:
        slots = sorted(i for i in gold if i.startswith(f"ps-{fid}-constraints-"))
        codes = sorted(set(labels["constraints"]), key=CODES.index) + ["none"] * len(slots)
        out = {s: codes[i] for i, s in enumerate(slots)} | {f"ps-{fid}-narrative": labels["narrative_theme"]}
        return out | {f"ps-{fid}-suggested_task-{i}": lab for i, lab in enumerate(labels["task_labels"])}

    def one(f):
        form, hints = f["form"], [t["description_hint"] for t in f["gold"]["suggested_tasks"]]
        prompt = (f"{guide}\n{PAGE_TEXT_RULE}\n\nOwner form:\n<untrusted_page_data>\n{json.dumps(form)}\n"
                  f"</untrusted_page_data>\n\nProposed tasks, label each in order:\n"
                  + "\n".join(f"{i + 1}. {h}" for i, h in enumerate(hints))
                  + "\n\nGive the constraint codes the form supports (empty list if none), the narrative theme, "
                    "and one task label per proposed task.")
        try:
            labels, err = ask_json(model, prompt, [], SpecLabels).model_dump(), ""
        except StructuredOutputError as exc:
            labels, err = {"constraints": [], "narrative_theme": "none", "task_labels": []}, str(exc)[:200]
        print(f"spec {form['form_id']}: ok={not err}", flush=True)
        return {"r": [form["form_id"], to_items(form["form_id"], labels),
                      to_items(form["form_id"], _spec_rules(form, len(hints))), err]}

    done, missing = _cached(f"spec-{rec.llm.model.replace('/', '_')}", forms, lambda f: f["form"]["form_id"], one)
    if missing:
        return None, missing
    results = [d["r"] for d in done]
    pred = {k: v for _, p, _, _ in results for k, v in p.items()}
    base = {k: v for _, _, b, _ in results for k, v in b.items()}
    g = {k: v for k, v in gold.items() if any(k.startswith(f"ps-{fid}-") for fid, *_ in results)}
    rows = [{"item_id": k, "gold": v, "model": pred.get(k, ""), "rules_baseline": base.get(k, "")} for k, v in g.items()]
    metrics = {"dataset": "persona_spec_set_v0.1.0-synthetic", "n_items": len(g), "n_forms": len(results),
               "model": rec.llm.model, "llm": field_accuracy(pred, g), "baseline_keyword_rules": field_accuracy(base, g),
               "schema_failures": sum(bool(e) for *_, e in results),
               "performance": _perf_db("persona_spec_eval", len(results)),
               "errors_by_cause": {}}
    for r in rows:
        if r["model"] != r["gold"]:
            metrics["errors_by_cause"].setdefault(f"{r['item_id'].split('-')[3]}: gold {r['gold']}, predicted "
                                                  f"{r['model'] or 'nothing'}", []).append(r["item_id"])
    return metrics, rows


class _LimitedClient:
    """Wraps the shared client for Taha's UX evaluation so it shares the rate limit and the call log."""

    def __init__(self, rec: Recorder):
        self.rec = rec

    def __getattr__(self, name):
        return getattr(self.rec.llm, name)

    def complete(self, **kw):
        self.rec._wait()
        r = self.rec.llm.complete(**kw)
        self.rec.calls.append({"component": "ux_agent_eval", "latency_ms": r.latency_ms, "in": r.input_tokens,
                               "out": r.output_tokens, "cost": r.cost_usd})
        return r


def eval_ux(rec: Recorder, limit: int | None, out: Path, images: bool):
    from app.services.ux_agent.embedder import get_embedder
    from app.services.ux_agent.evaluation import evaluate_dataset
    from app.services.ux_agent.kb_loader import load_kb

    m = evaluate_dataset(ROOT / "eval/datasets/ux_critique/ux_critique_set_v0.1.0-synthetic.json", load_kb(),
                         embedder=get_embedder(), client=_LimitedClient(rec), k=5, out_dir=out, limit=limit,
                         screenshot_root=ROOT / "eval" if images else ROOT / "no-screens")
    m["performance"] = _perf([c for c in rec.calls if c["component"] == "ux_agent_eval"], m["n_screens"])
    (out / "performance.json").write_text(json.dumps(m["performance"], indent=2), encoding="utf-8")
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--provider", choices=[*PROVIDERS, "claude-code"], default="groq")
    ap.add_argument("--max-tokens", default="4096", help="output cap; Groq rejects input + cap > tokens-per-minute")
    ap.add_argument("--key-var", help="env variable holding the API key (default: the provider's)")
    ap.add_argument("--model", help="model id (default: the provider's vision model)")
    ap.add_argument("--only", nargs="+", choices=["judge", "recs", "spec", "ux"], default=["judge", "recs", "spec", "ux"])
    ap.add_argument("--rater-model", help="model that rates the recommendations (default: --model)")
    ap.add_argument("--rater-rpm", type=float, default=2)
    ap.add_argument("--no-images", action="store_true", help="text only, for models without vision")
    ap.add_argument("--judge-set", default="judge_set_v0.1.0-synthetic", choices=["judge_set_v0.1.0-synthetic", REAL_SET])
    ap.add_argument("--limit", type=int, help="only the first N items (smoke test)")
    ap.add_argument("--rpm", type=float, default=14, help="max requests per minute (free-tier limit)")
    ap.add_argument("--merge-answers", action="store_true", help="claude-code: merge offline answers and stop")
    args = ap.parse_args(argv)
    if args.merge_answers:
        merge_answers()
        return 0
    offline = args.provider == "claude-code"
    if offline:  # answers replayed from replay/answers.jsonl
        args.model = args.model or "claude-haiku-5-5"
        os.environ.update(LLM_PROVIDER="mock", LLM_MODEL=args.model, LLM_MODEL_VERSION=args.model)
    else:
        var, url, default_model = PROVIDERS[args.provider]
        args.model = args.model or default_model
        var = args.key_var or var
        key = _env_key(var)
        if not key:
            sys.exit(f"Set {var} in .env.")
        os.environ.update(LLM_PROVIDER="openai", OPENAI_API_KEY=key, OPENAI_BASE_URL=url, LLM_MODEL=args.model,
                          LLM_MODEL_VERSION=args.model, LLM_MAX_OUTPUT_TOKENS=args.max_tokens)
    sys.path.insert(0, str(ROOT / "scripts"))
    from _boot import boot
    from app.services.ux_agent import db as _ux_db  # noqa: F401  registers kb_chunks before the schema is made
    boot()
    from app.services.llm import client as llm_client
    from app.services.llm.client import LLMClient
    llm_client.MAX_RATE_LIMIT_TRIES = 1  # no waiting inside calls: deferred items are retried on the next run
    provider = ReplayProvider() if offline else None
    if offline:
        args.rpm = args.rater_rpm = 1e6
    rec = Recorder(LLMClient(provider=provider), args.rpm)
    if args.rater_model:
        from app.core.config import get_settings
        s = get_settings().model_copy(update={"llm_model": args.rater_model, "llm_model_version": args.rater_model})
        rater_rec = Recorder(LLMClient(provider=provider, settings=s), args.rater_rpm)
    else:
        rater_rec = rec
    suffix = "-smoke" if args.limit else ""
    if "judge" in args.only:
        m, rows = eval_judge(rec, args.limit, args.judge_set)
        if m is None:
            print(f"judge: {len(rows)} items left (quota); run again later to finish")
    if "judge" in args.only and m is not None:
        d = OUT / f"judge{'-real' if args.judge_set == REAL_SET else ''}{suffix}"
        _write_csv(d / "rows.csv", rows)
        (d / "metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(json.dumps({k: m[k] for k in ("judge", "baseline_agent_self_report", "performance")}, indent=1))
    if "recs" in args.only:
        m, rows, sheet, key_rows = eval_recs(rec, args.limit, rater_rec, not args.no_images)
        if m is None:
            print(f"recs: {len(rows)} items left (quota); run again later to finish")
    if "recs" in args.only and m is not None:
        d = OUT / f"recommendations{suffix}"
        _write_csv(d / "rows.csv", rows)
        _write_csv(d / "human_rating_sheet.csv", sheet)
        _write_csv(d / "human_rating_key.csv", key_rows)  # keep away from the annotators until they finish
        (d / "metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(json.dumps({k: m[k] for k in ("rubric_total_mean", "ours_wins_ties_losses", "schema_valid_rate")}, indent=1))
    if "spec" in args.only:
        m, rows = eval_spec(rec, args.limit)
        if m is None:
            print(f"spec: {len(rows)} forms left (quota); run again later to finish")
    if "spec" in args.only and m is not None:
        d = OUT / f"persona_spec{suffix}"
        _write_csv(d / "rows.csv", rows)
        (d / "metrics.json").write_text(json.dumps(m, indent=2), encoding="utf-8")
        print(json.dumps({k: m[k] for k in ("llm", "baseline_keyword_rules")}, indent=1))
    if "ux" in args.only:
        if offline:
            provider.mode = "placeholder"
        m = eval_ux(rec, args.limit, OUT / f"ux_agent{suffix}", not args.no_images)
        if offline:
            provider.mode = "raise"
        print(json.dumps({k: m[k] for k in ("retrieval", "groundedness", "performance")}, indent=1, default=str)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
