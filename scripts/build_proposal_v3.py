"""Build RoleLens_Proposal_v3.pdf = revision note + the team's v2 proposal (unchanged, diagrams intact) + Part B update.

Part B numbers (token use, cost, run counts) are read from the database at build time. Research claims (question, H1/H2,
conditions, controls, metrics) are NOT changed; the revision note says so explicitly so the supervisor can see what moved.
  python scripts/build_proposal_v3.py [--v2 RoleLens_Proposal_v2.pdf] [--out docs/RoleLens_Proposal_v3.pdf]
"""
import argparse
import html
import tempfile
from datetime import date
from pathlib import Path

import numpy as np
from _boot import ROOT, boot
from pypdf import PdfReader, PdfWriter

ap = argparse.ArgumentParser()
ap.add_argument("--v2", default=str(ROOT / "RoleLens_Proposal_v2.pdf"))
ap.add_argument("--out", default=str(ROOT / "docs" / "RoleLens_Proposal_v3.pdf"))
ap.add_argument("--repo", default="https://github.com/Taha-tech05/RoleLens")
a = ap.parse_args()
boot()

from app.database.connection import session_scope  # noqa: E402
from app.database.models import Run  # noqa: E402
from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.freeze import is_frozen  # noqa: E402

with session_scope() as s:
    done = s.query(Run).filter(Run.status == "completed").all()
tok = [r.total_tokens for r in done]
cost = [r.total_cost for r in done if r.total_cost is not None]
steps = [r.total_steps for r in done]
b = [r for r in done if r.dashboard == "dashboard_b"]
n_runs, mean_tok, p95_tok = len(done), int(np.mean(tok)), int(np.percentile(tok, 95))
mean_cost = float(np.mean(cost)) if cost else None
full_cost = (mean_cost * 300) if mean_cost else None
frozen = is_frozen(default_config().version)
cfg = default_config()
e = html.escape


def table(head, rows):
    h = "".join(f"<th>{e(x)}</th>" for x in head)
    return "<table><tr>" + h + "</tr>" + "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows) + "</table>"


CSS = """@page { size: A4; margin: 18mm 16mm; }
body{font-family:'Times New Roman',serif;font-size:11pt;line-height:1.4;color:#111}
h1{font-size:19pt;margin:0 0 4pt} h2{font-size:14pt;margin:16pt 0 4pt;page-break-after:avoid} h3{font-size:11.5pt;margin:10pt 0 3pt}
table{border-collapse:collapse;width:100%;margin:6pt 0 10pt;font-size:9.4pt} tr{page-break-inside:avoid}
th,td{border:1px solid #888;padding:3pt 5pt;vertical-align:top;text-align:left} th{background:#dfe6ee}
.box{border-left:4px solid #1f3a5f;background:#eef2f7;padding:6pt 10pt;margin:8pt 0} .warn{border-left-color:#b03a2e;background:#fbeeec}
.small{font-size:9.5pt;color:#444}"""

REVISION = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>RoleLens: Revised Proposal v3 (revision note)</h1>
<div class="small">AI-4009 Generative AI - Assignment 3 - Track: R&amp;D Product - {date.today().isoformat()}<br>
Muhammad Ali (i230008), Taha, Hasan &nbsp;|&nbsp; GitHub: {e(a.repo)} &nbsp;|&nbsp; Deployed application: <i>not yet deployed (Hasan, task H6)</i></div>

<h2>What this version is</h2>
<p>v3 keeps the v2 proposal below <b>unchanged</b> (Part A: all sections, tables and diagrams) and adds <b>Part B</b>, an update with the implementation status,
the evaluation plan per AI component, measured costs and the risks that actually occurred. It is a status update, not a change of direction.</p>
<div class="box"><b>Unchanged since v2:</b> the single primary contribution (literacy and digital skill enforced as code-level constraints); the research question;
H1 and H2; conditions C1, C2, C3 (C2 and C3 with identical prompt text); the experimental controls (same model and version, temperature 0, 35 steps, same token budget,
snapshot reset before every run); the primary metrics (recall, precision, false-alarm rate on matched clean screens, agent-found findings only); the two-dashboard design; the track (R&amp;D Product).</div>
<div class="box warn"><b>Changed or newly specified in v3 (see Part B):</b> (1) concrete Persona Engine parameter values and one pipeline-order decision; (2) the cost estimate, now based on
measured token use; (3) the evaluation plan per AI component (Assignment 3, Section 8); (4) milestone status; (5) realised risks and their handling;
(6) the AI-tools declaration. <b>Approval:</b> the supervisor must approve this version before submission; the approval email or meeting note is to be attached to the submission package (not included here).</div>
<h2>Contents</h2>
<p>Part A - Revised Proposal v2 (13 pages, unchanged). Part B - Update: B1 status of the implementation target; B2 Persona Engine parameters as implemented; B3 evaluation of AI components;
B4 measured performance and revised cost; B5 milestone status; B6 risks realised; B7 evidence so far and what it does not show; B8 AI tools declaration.</p>
</body></html>"""

target_rows = [
    ["Setup, tasks and expected outcomes, persona spec", "Done: task validation and loaders, persona-spec builder (Taha), owner-confirmed personas for Dashboard B; Dashboard A personas pending confirmation"],
    ["Persona Engine (low and high levels)", "Done and unit-tested; medium implemented as well; <b>parameter freeze pending</b>"],
    ["Persona agents, 2 roles, snapshot reset", "Done: C1/C2/C3 run on Dashboard B (real) and a synthetic fixture; reset hash identical over 10 resets on Dashboards A and B, both roles"],
    ["Outcome checker", "Done: URL, text and database (approved read-only queries); LLM-judge adapter wired to Hasan's judge"],
    ["Deterministic checks", "Done by Hasan (dead-control probe, broken flows, axe-core; detector set of 56 controls)"],
    ["UX agent with RAG", "Service, API and CLI done by Taha (45 Nielsen chunks); real critique run and model agreement pending"],
    ["Synthesis, ranking, recommendations", "Synthesis and run-diff services done; recommendation writer wired through the shared client; synthesis/diff API routes pending"],
    ["Report, issue review and replay, before/after", "Frontend pages built by Hasan; compare page waits for the diff API"],
    ["Dashboards A and B, labelled sets", "Both dashboards built (A: 30 planted issues, B: 27); detector set 56; persona-spec set 60; judge set and UX set prepared as <b>synthetic</b> stand-ins; recommendation set pending"],
    ["Primary experiment", "<b>Not run yet.</b> Pilots only (below); full run needs the freeze, Dashboard A personas and a higher-limit model tier"],
    ["Deployment", "Not yet deployed (Hasan, H6); everything runs locally with <code>npm run dev</code> and PostgreSQL on Supabase"]]

param_rows = [
    ["Reading budget", f"{cfg.reading_budget_words['low']} / {cfg.reading_budget_words['medium']} words per block; headings, labels, status and error blocks exempt", "as v2"],
    ["Vocabulary filter", f"top-{cfg.vocab_top_n['low']} (low) / top-{cfg.vocab_top_n['medium']} (medium) English words (public frequency list) plus the domain-jargon list", "v2 left the cut-offs open; now fixed"],
    ["Icon / hidden controls", "icon-only shown as [icon]; hover-only menus removed (low); tooltip only after hover (medium)", "as v2; hover detection covers CSS :hover and marker attributes"],
    ["Error messages", "low: technical codes -> [error text]; medium: plain-language part only", "as v2"],
    ["Patience", f"{cfg.patience_backtracks['low']} back-tracks / {cfg.patience_steps['low']} steps; {cfg.patience_backtracks['medium']} / {cfg.patience_steps['medium']}; {cfg.patience_backtracks['high']} / {cfg.patience_steps['high']}; never beyond 35", "as v2"],
    ["Pipeline order", "reading, <b>controls, vocabulary</b>, errors, patience", "controls moved before vocabulary so the vocabulary filter acts on the strings the agent can actually see"]]

eval_rows = [
    ["Persona agents (tool calling)", "Planted-issue labels: A 30 + B 27 (usable only after the parameter freeze)", "Task success, steps per task, tool-call success, first-reply validity; recall, precision, false-alarm rate (agent-found only)", "C1 generic and C2 prompt-only", "Measured per run; partial error analysis done"],
    ["Persona spec builder (Taha)", "60 labelled fields from 10 synthetic forms", "Field-level accuracy, schema-valid rate", "Prompt without crawl summary", "Ali second-annotates (pending)"],
    ["UX agent with RAG (Taha)", "60 screens: my set is synthetic (30 violations, 30 none)", "Precision, recall, Recall@K, groundedness", "No retrieval", "Real public-dashboard set pending"],
    ["LLM judge (Hasan)", "57 items from end-state checks (synthetic stand-in)", "Accuracy, Cohen's kappa", "Code-based checks", "Real set after the freeze"],
    ["Recommendation writer (Hasan)", "50 pairs rated on a rubric", "Rubric scores, kappa", "Generic prompt", "Set pending; Ali second-annotates"],
    ["Every component", "-", "Latency (median, p95), cost per request, failure and fallback rate", "-", "Measured for the persona agents (B4)"]]

risk_rows = [
    ["Agent cost and flakiness", "Provider rate limits (7 events), an invalid key (11) and a provider quirk rejecting valid JSON replies (4) interrupted runs", "Client waits and retries; provider adapter recovers the model's own JSON; interrupted runs are reset and rerun; runs are resumable"],
    ["Constraints do not change behaviour", "Not yet testable (no recall/H2 data)", "Unchanged: reported as a valid result either way"],
    ["Persona parameters arbitrary", "Values fixed and documented; freeze mechanism with hash and commit built", "Freeze, then sensitivity analysis"],
    ["Snapshot instability", "Dashboard A's page hash differed on every reset (changing asset URLs)", "Hash now ignores cache-buster parameters; 10 identical resets on both dashboards"],
    ["Free-tier model limits", "200,000 tokens per day per organisation", "Use a higher-limit tier or spread runs over days; token use per run is small (B4)"]]

BODY = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<h1>Part B - Update to the proposal (v3)</h1>
<div class="small">Status as of {date.today().isoformat()}. Numbers in B4 and B7 come from the project database.</div>

<h2>B1. Status of the implementation target (v2 Section 13)</h2>
{table(["Component", "Status"], target_rows)}

<h2>B2. Persona Engine parameters as implemented (v2 Section 5)</h2>
<p>Values are experimental starting values, not claims about real people. Freeze status: <b>{'frozen' if frozen else 'not yet frozen (due before the primary experiment)'}</b>, configuration <code>{cfg.version}</code>.</p>
{table(["Mechanism", "Implemented value", "Relation to v2"], param_rows)}

<h2>B3. Evaluation of AI components (Assignment 3, Section 8)</h2>
<p>Each AI component has a labelled set of at least 50 examples kept apart from the examples used to write prompts, quantitative metrics, a baseline, an error analysis (at least ten failures grouped by cause), and latency and cost per request.
The Persona Engine, outcome checker, reset and statistics are deterministic code and are evaluated through the persona-agent experiment and unit tests.</p>
{table(["AI component", "Labelled set", "Metrics", "Baseline", "Status"], eval_rows)}

<h2>B4. Measured performance and revised cost estimate (replaces the token estimate in v2 Section 16)</h2>
<p>v2 assumed about 30 steps and 5,000 input tokens per step, i.e. 150,000-200,000 tokens per run. Measured on {n_runs} completed real-model runs:
mean <b>{mean_tok:,}</b> tokens per run (95th percentile {p95_tok:,}), mean <b>{np.mean(steps):.1f}</b> steps per run, because the constrained observations are short and the tasks finish quickly.
At the Groq list price for gpt-oss ({f'mean ${mean_cost:.5f} per run' if mean_cost else 'price not set'}), the full 300-run experiment would cost about {f'${full_cost:.2f}' if full_cost else 'n/a'} in model fees.
The limiting factor is the free tier's daily token cap (200,000 tokens per organisation), which at about {mean_tok:,} tokens per run allows roughly {int(200000 / max(mean_tok, 1))} runs per day; a higher-limit tier or several days are needed.
Prices come from GroqDocs and should be re-confirmed before use; harder tasks on Dashboard A may use more tokens than these pilots.</p>

<h2>B5. Milestone status (v2 Section 15)</h2>
{table(["Milestone", "Exit criterion", "Status"], [
    ["M1 repo, backend, database", "Site resets and runs headless", "Met"],
    ["M2 Dashboard A, snapshot reset, first run", "First end-to-end run logged", "Met (agent run end to end on Dashboard B and a fixture; reset verified on A and B)"],
    ["M3 Persona Engine, outcome checker, deterministic checks, labelled sets for A", "C1-C3 run on Dashboard A", "Components met; <b>C1-C3 on Dashboard A not yet run</b> (needs confirmed personas and the freeze)"],
    ["M4 UX agent with RAG, synthesis, report, review/replay, diff, Dashboard B", "Working product", "Largely built; API routes for synthesis/diff and deployment pending"],
    ["M5 Primary experiment on Dashboard A, write-up", "Results tables and report", "Pending"]])}

<h2>B6. Risks that occurred (v2 Section 18)</h2>
{table(["Risk", "What happened", "Handling"], risk_rows)}

<h2>B7. Evidence so far, and what it does not show</h2>
<p>Pilots with a real model (gpt-oss through Groq) ran on the real Dashboard B (clean version, {len(b)} completed runs, {sum(1 for r in b if r.success)} reached the expected end state) and on a synthetic fixture.
In these pilots one run per cell exists, so <b>nothing can be said about C2 versus C3, H1 or H2</b>. They show that the chain works on real systems: reset, agent, outcome check against the dashboard's own database, trace and screenshots, logging, and export.
One pattern worth testing properly: the only failures so far were C3 low-level runs where the Persona Engine removed a hover-only control or exhausted the patience budget; the same tasks succeeded at the high level and under C2.</p>

<h2>B8. AI tools declaration (Muhammad Ali's part)</h2>
<p>Claude (Anthropic) through Claude Code was used to generate and refactor the research backend (setup and logging, snapshot reset, persona agents, Persona Engine, outcome checker, experiment runner, statistics), its tests, scripts and documentation, and to debug failures, under my direction; I ran and reviewed the results.
At run time the persona agents use gpt-oss models served by Groq. The Persona Engine, outcome checker, reset, runner and statistics are deterministic code. All dashboards use synthetic data. Taha and Hasan declare their own tools; the combined declaration is in <code>docs/ai_tools_declaration.md</code>.</p>
</body></html>"""

from playwright.sync_api import sync_playwright  # noqa: E402

tmpdir = Path(tempfile.mkdtemp())
footer = '<div style="font-size:8px;width:100%;text-align:center;color:#666">RoleLens proposal v3 - LABEL - page <span class="pageNumber"></span> / <span class="totalPages"></span></div>'
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page()
    for name, doc, label in (("rev", REVISION, "revision note"), ("partb", BODY, "Part B update")):
        (tmpdir / f"{name}.html").write_text(doc, encoding="utf-8")
        pg.goto((tmpdir / f"{name}.html").as_uri())
        pg.pdf(path=str(tmpdir / f"{name}.pdf"), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>", footer_template=footer.replace("LABEL", label),
               margin={"top": "18mm", "bottom": "18mm", "left": "16mm", "right": "16mm"})
    br.close()

w = PdfWriter()
for src in (tmpdir / "rev.pdf", Path(a.v2), tmpdir / "partb.pdf"):
    for page in PdfReader(str(src)).pages:
        w.add_page(page)
w.add_outline_item("Revision note (v3)", 0)
n_rev = len(PdfReader(str(tmpdir / "rev.pdf")).pages)
w.add_outline_item("Part A - Revised Proposal v2 (unchanged)", n_rev)
w.add_outline_item("Part B - Update (v3)", n_rev + len(PdfReader(a.v2).pages))
out = Path(a.out)
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("wb") as fh:
    w.write(fh)
print("written:", out, "| pages:", len(PdfReader(str(out)).pages), "| v2 kept:", len(PdfReader(a.v2).pages), "pages")
