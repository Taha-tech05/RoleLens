"""Build the final report PDF. EVERY number in the results sections is read from the database at build time, so the
report can be regenerated after the real experiment:   python scripts/build_report.py [--out docs/RoleLens_Ali_Final_Report.pdf]
The report states honestly what exists (pilots) and what does not (frozen parameters, Dashboard A, planted-label metrics).
"""
import argparse
import html
from datetime import date
from pathlib import Path

from _boot import ROOT, boot

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=str(ROOT / "docs" / "RoleLens_Ali_Final_Report.pdf"))
ap.add_argument("--html", default=None, help="also keep the intermediate HTML here")
a = ap.parse_args()
boot()

from app.api.routes.evaluation import _checklist  # noqa: E402
from app.database.connection import session_scope  # noqa: E402
from app.database.models import Run  # noqa: E402
from app.services.evaluation.error_analysis import error_analysis  # noqa: E402
from app.services.evaluation.performance import performance_report  # noqa: E402
from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.freeze import is_frozen  # noqa: E402

e = html.escape
ORDER = ["C1", "C2-low", "C2-high", "C3-low", "C3-high"]


def f(v, d=2, pre="", suf=""):
    return "n/a" if v is None else f"{pre}{v:.{d}f}{suf}"


def pc(v):
    return "n/a" if v is None else f"{v * 100:.0f}%"


def table(head, rows):
    h = "".join(f"<th>{e(str(x))}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f"<table><tr>{h}</tr>{b}</table>"


# ------------------------------------------------------------------ data (all from the database)
with session_scope() as s:
    runs = s.query(Run).all()
real_b = sorted({r.experiment_id for r in runs if r.dashboard == "dashboard_b" and r.experiment_id})
real_a = sorted({r.experiment_id for r in runs if r.dashboard == "dashboard_a" and r.experiment_id})
perf_all = performance_report()
perf_b = performance_report(real_b[0]) if real_b else None
err = error_analysis()
chk = _checklist(perf_all, err, None)
frozen = is_frozen(default_config().version)
models = ", ".join(perf_all["models"]) or "n/a"

with session_scope() as s:
    b_rows = []
    if real_b:
        for r in s.query(Run).filter(Run.experiment_id == real_b[0], Run.status == "completed").order_by(Run.order_index):
            b_rows.append([r.order_index, r.condition, r.literacy_level or "-", r.task_id, r.role, "yes" if r.success else "NO",
                           r.total_steps, r.termination_reason, f"{r.total_tokens:,}", r.outcome_type])


def cfg_table(p):
    rows = []
    for c in sorted(p["by_config"], key=lambda x: ORDER.index(x) if x in ORDER else 99):
        g = p["by_config"][c]
        rows.append([c, g["runs"], pc(g["success_rate"]), pc(g["abandonment_rate"]), f(g["steps_per_task_mean"], 1),
                     pc(g["tool_call_success_rate"]), pc(g["first_reply_valid_rate"]),
                     f(g["run_latency_s_median"], 1), f(g["cost_per_run_usd"], 5, "$")])
    return table(["Config", "Runs", "Success", "Abandoned", "Steps/task", "Tool-call success", "First reply valid",
                  "Run latency s (median)", "Cost/run"], rows)


o = perf_all["overall"]
mark = {"done": "&#10003;", "partial": "&#9680;", "pending": "&#9675;"}
checklist_html = table(["", "Requirement (Section 8)", "Evidence"],
                       [[mark[c["status"]], e(c["label"]), e(c["detail"])] for c in chk])
cause_html = table(["Cause", "Layer", "Count", "What will be done"],
                   [[e(g["cause"]), g["layer"], g["count"], e(g["planned_action"])] for g in err["causes"]])
cfg = default_config()
status_box = (
    f"<b>Honest status.</b> A1-A8 are implemented and tested. The Persona Engine parameters are "
    f"<b>{'frozen' if frozen else 'NOT frozen yet'}</b>. Real-LLM runs exist on the real Dashboard B "
    f"({sum(1 for r in runs if r.dashboard == 'dashboard_b' and r.status == 'completed')} completed runs, one run per cell) "
    f"and on a synthetic fixture site; <b>no run has been made on Dashboard A</b> and the planted-issue labels have not been used. "
    f"The numbers below therefore show that the pipeline works with a real model and database; <b>they do not test the research "
    f"hypotheses H1 or H2</b>.")

HTML = f"""<!doctype html><html><head><meta charset="utf-8"><title>RoleLens - final report (Muhammad Ali)</title><style>
@page {{ size: A4; margin: 17mm 15mm; }}
body{{font-family:Arial,Helvetica,sans-serif;font-size:10.3pt;line-height:1.45;color:#1b1b1b}}
h1{{font-size:21pt;margin:0 0 4pt;color:#12355b}} h2{{font-size:14pt;color:#12355b;border-bottom:2px solid #12355b;padding-bottom:2pt;margin-top:18pt;page-break-after:avoid}}
h3{{font-size:11pt;margin:10pt 0 3pt;color:#12355b;page-break-after:avoid}}
table{{border-collapse:collapse;width:100%;margin:6pt 0 10pt;font-size:8.8pt}} tr{{page-break-inside:avoid}}
th,td{{border:1px solid #9aa7b5;padding:3pt 5pt;vertical-align:top;text-align:left}} th{{background:#e8eef5}}
.note{{border-left:4px solid #c0392b;background:#fdf2f0;padding:6pt 10pt;margin:8pt 0}} .sub{{color:#555}} .small{{font-size:8.8pt;color:#444}}
code{{font-family:Consolas,monospace;font-size:8.8pt;background:#f1f3f5;padding:0 2pt}}
</style></head><body>
<h1>RoleLens: Literacy-Aware Persona Agents for Usability Testing</h1>
<div class="sub">Final report - Muhammad Ali (i230008): Persona Engine, persona agents, outcome checker, experiment runner, statistics<br>
AI-4009 Generative AI - Assignment 3 - generated {date.today().isoformat()} from the project database</div>
<div class="note">{status_box}</div>

<h2>1. Research question and hypotheses</h2>
<p>Under identical tasks, interface states, model and budgets, do persona agents with <i>enforced</i> literacy and digital-skill constraints find more of the
planted role-specific usability problems than (a) a generic agent and (b) the same persona given only as prompt text, without increasing false reports?</p>
<p><b>H1.</b> Enforced-persona agents have higher recall on planted comprehension and discoverability problems than both baselines, at similar precision.
<b>H2 (manipulation check).</b> Low-level persona agents fail or abandon on planted jargon, icon-only and hidden-control problems where high-level agents succeed, while both behave alike on clean screens.
The central comparison is <b>C2 vs C3</b>: identical prompt text; only the observation differs, so any difference is caused by enforcement and not by a better prompt.
A null or unexpected result is a valid result and will be reported as such.</p>

<h2>2. Method</h2>
<p><b>Design.</b> 2 dashboards x 2 roles x 5 tasks; C1 (generic) once, C2 (prompt-only) and C3 (enforced) at low and high; 3 repetitions each (about 300 runs). The run order is a seeded shuffle; the seed and configuration are stored so the order can be reconstructed.
Controls identical for all conditions: one model with its version pinned, temperature 0, step budget 35, token budget, tasks and expected outcomes, persona text (C2 = C3), and the browser starting state.</p>
<p><b>Agents.</b> Each step the agent receives the task, the persona text (C2/C3), a short history and an observation, and answers with one JSON action from a fixed set (click, type, select, hover, back, finish, give_up, report_issue), validated with Pydantic and retried once. Elements are addressed by ids from the latest observation, never selectors; page text is wrapped as untrusted data.</p>
<h3>Persona Engine (deterministic code, between browser and agent)</h3>
{table(["Filter", "Low", "Medium", "High"], [
    ["Reading budget", f"{cfg.reading_budget_words['low']} words per text block (headings, labels, status, errors kept)", f"{cfg.reading_budget_words['medium']} words", "full text"],
    ["Vocabulary", f"outside top-{cfg.vocab_top_n['low']} English words or in the jargon list -> [unfamiliar word]", f"top-{cfg.vocab_top_n['medium']}; jargon masked unless a lay term", "none"],
    ["Icon / hidden controls", "icon-only -> [icon]; hover-only menus removed; hover is a no-op", "tooltip text only after hover", "normal accessible view"],
    ["Error messages", "technical codes -> [error text]", "plain-language part only", "full message"],
    ["Patience", f"{cfg.patience_backtracks['low']} back-tracks / {cfg.patience_steps['low']} steps", f"{cfg.patience_backtracks['medium']} / {cfg.patience_steps['medium']}", f"{cfg.patience_backtracks['high']} / {cfg.patience_steps['high']}"]])}
<p>On exhaustion of patience the engine forces <code>give_up("too confusing")</code> before the model is asked; patience can only stop a run earlier than 35 steps. The engine edits only the agent's copy of the page; the real DOM, the outcome checker and the database are untouched.
These values are experimental starting values, <b>not</b> facts about real people. They are to be frozen before the primary experiment (version, SHA-256, git commit, timestamp recorded) and probed with a one-step lower/higher sensitivity configuration. Current status: <b>{'frozen' if frozen else 'not frozen'}</b> (version <code>{cfg.version}</code>).</p>
<p><b>Snapshot reset.</b> Before every run: restore the approved seed snapshot, clear sessions and caches, create a fresh browser context, hash the key tables and the normalised first-page DOM, and store the hash with the run. Ten consecutive resets gave an identical hash on the real Dashboard B (both roles) and on the real Dashboard A (both roles) after cache-buster URL parameters were excluded from the DOM hash.</p>
<p><b>Outcomes.</b> Success is decided from the final state (URL match, expected text, or an approved read-only parameterised database query), so any valid path counts; outcomes that cannot be checked in code would go to an LLM judge and be flagged judge-based.</p>
<p><b>Data and statistics.</b> Every model call (model, tokens, latency, cost), every trace step (observation, reasoning, action, screenshot with outlined target, validation) and every outcome is stored in PostgreSQL and exported to CSV. Planned analysis: recall, precision (from review labels) and false-alarm rate counting <b>agent-found findings only</b>;
task success, steps, back-tracks, abandonment, efficiency, cost, latency; mean +- SD over three repetitions; paired Wilcoxon signed-rank tests (per task and across tasks) for C1 vs C2, C1 vs C3, C2 vs C3; H2 comparison of low and high.</p>

<h2>3. Implementation and verification</h2>
<p>FastAPI backend, SQLAlchemy and Alembic on PostgreSQL 17 with pgvector (Supabase), a provider-independent LLM client that logs every call, Playwright browser control, and a Next.js UI (dashboards, Persona Engine viewer, run, report, review and results pages) started with <code>npm run dev</code>.
The backend test suite has 226 tests (184 non-browser tests pass in about 33 s); tests for the filters include leakage tests (secret strings never reach the observation) and a check that the engine does not modify the real DOM.
Real defects found while running on the real systems and fixed: Dashboard A's asset cache-buster URLs made the page hash unstable; Groq's gpt-oss rejects some valid replies (HTTP 400 tool_use_failed), which the provider adapter now recovers; the cost-basis text overflowed a 64-character column on PostgreSQL; provider rate limits now trigger wait-and-retry.</p>

<h2>4. Evaluation of the AI component (assignment Section 8)</h2>
<p>The AI component implemented here is the persona agent (LLM with tool calling). The Persona Engine, outcome checker, reset and statistics are deterministic code. The checklist is computed from stored data, so an item is ticked only when its evidence exists.</p>
{checklist_html}
<p class="small">Definitions: request = one model call; fallback = share of steps that needed the retry-once repair, plus provider replies recovered from a rejected generation; tool-call success = element actions whose execution succeeded / all element actions; first-reply valid = steps valid and legal on the first reply.</p>

<h2>5. Preliminary results (pilots; not hypothesis tests)</h2>
<h3>5.1 Real Dashboard B, clean version (no planted-issue flags), model {e(models)}</h3>
{table(["#", "Cond", "Level", "Task", "Role", "Success", "Steps", "Ended", "Tokens", "Outcome check"], b_rows) if b_rows else "<p>No completed run on Dashboard B.</p>"}
<p>Each cell has one run, so no comparison between conditions is statistically supportable. The runs show that the full chain works on a real site: reset, agent, outcome check against the real database with the dashboard owner's verification queries, trace and screenshots stored, and costs logged.</p>
<h3>5.2 All stored runs by condition (including the synthetic fixture pipeline check)</h3>
{cfg_table(perf_all)}
<h3>5.3 Latency, cost and reliability per request (all stored calls)</h3>
{table(["Metric", "Value"], [
    ["Requests / failed", f"{o['requests']} / {o['errors']} (failure rate {pc(o['failure_rate'])})"],
    ["Latency", f"median {f(o['latency_ms_median'], 0)} ms, 95th percentile {f(o['latency_ms_p95'], 0)} ms"],
    ["Cost per request", f(o['cost_per_request_usd'], 5, '$') + " (Groq list price from GroqDocs, uncached input rate; confirm before citing)"],
    ["Fallback (retry-once)", f"{pc(o['retry_fallback_rate'])} of steps; {o['recovered_provider_replies']} provider replies recovered"],
    ["Tool-call success", pc(o['tool_call_success_rate'])],
    ["First reply valid", pc(o['first_reply_valid_rate'])]])}

<h2>6. Error analysis</h2>
<p>{err['total_failure_examples']} failure examples were found in the stored data ({err['agent_layer_examples']} agent-level, {err['infrastructure_layer_examples']} infrastructure), grouped by cause below
(requirement: at least 10 - {'met' if err['meets_min_examples'] else 'not met'}). Infrastructure failures (rate limits, an invalid key, a provider quirk) say nothing about agent behaviour and were rerun after the fix;
the most frequent agent-level item is an invalid first reply that the retry-once fallback repaired. Forced give-ups under the patience budget are the intended C3 effect, not bugs.
The full list with run ids and steps is in <code>docs/error_analysis_pilots.md</code>.</p>
{cause_html}

<h2>7. Limitations and threats to validity</h2>
<ul>
<li>No Dashboard A run yet (it needs owner-confirmed personas), the parameters are not frozen, and the planted-issue labels have not been used: recall, precision, false-alarm rate, H1 and H2 are <b>not yet measured</b>.</li>
<li>One run per cell in the pilots; per-task Wilcoxon tests have only 3 pairs (smallest attainable two-sided p = 0.25), so the across-task test will be primary.</li>
<li>Persona parameters are starting values, not facts about real populations; hover-only detection covers CSS <code>:hover</code> rules and marker attributes, not JavaScript-only menus; rare proper names can be masked by the vocabulary filter at low level.</li>
<li>One model family (gpt-oss through Groq). The free tier's daily token cap (200,000) prevents a full 300-run experiment; a higher-limit tier is needed. The model's own failure modes (invalid JSON replies, rejected generations) add noise to agent-found issues.</li>
<li>The judge and UX evaluation sets prepared for teammates' components are synthetic stand-ins; the Docker setup and the test suite on PostgreSQL were not validated.</li>
</ul>

<h2>8. Remaining work</h2>
<ol>
<li>Freeze the Persona Engine parameters and record the commit hash; then obtain the planted labels.</li>
<li>Run the first experiment on Dashboard A (needs confirmed personas), then the full design on both dashboards with a fixed, paid-tier model.</li>
<li>Compute recall, precision, false-alarm rate, Wilcoxon tests, H2 and the sensitivity analysis; replace the pilot section with those results (rerun this script).</li>
<li>Second annotation of the persona-spec and recommendation sets with Cohen's kappa; real judge and UX sets.</li>
</ol>

<h2>9. AI tools declaration (my part)</h2>
<p>Claude (Anthropic) through Claude Code generated and refactored most of the backend code, tests, scripts and documentation under my direction, and helped debug the failures listed above;
the persona agents in the pilots run on <code>gpt-oss</code> models served by Groq. The Persona Engine, outcome checker, reset, runner and statistics are deterministic code. All dashboards use synthetic data only.
See <code>docs/ai_tools_declaration.md</code>.</p>
</body></html>"""

out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
if a.html:
    Path(a.html).write_text(HTML, encoding="utf-8")
import tempfile  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

tmp = Path(tempfile.mkdtemp()) / "report.html"
tmp.write_text(HTML, encoding="utf-8")
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto(tmp.as_uri())
    pg.pdf(path=str(out), format="A4", print_background=True, display_header_footer=True, header_template="<span></span>",
           margin={"top": "17mm", "bottom": "17mm", "left": "15mm", "right": "15mm"},
           footer_template='<div style="font-size:8px;width:100%;text-align:center;color:#666">RoleLens final report - Muhammad Ali (i230008) - page <span class="pageNumber"></span> / <span class="totalPages"></span></div>')
    b.close()
print("written:", out, f"({out.stat().st_size // 1024} KB)")
