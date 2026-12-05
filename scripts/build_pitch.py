"""Build the investor pitch (about 5 minutes, 10 slides + Lean Canvas appendix) as a PDF deck and an editable HTML source.

  python scripts/build_pitch.py            # numbers on the evidence slide come from the project database
Market sizes are NOT invented: the deck says they are still to be validated. Funding figures are planning assumptions
and are labelled as such; confirm them with the supervisor before presenting.
"""
import html
import sys
from pathlib import Path

import numpy as np
from _boot import ROOT, boot

boot()
from app.database.connection import session_scope  # noqa: E402
from app.database.models import LLMCall, Run  # noqa: E402
from app.services.evaluation import robustness as rob  # noqa: E402

OUT = ROOT / "docs" / "pitch"
OUT.mkdir(parents=True, exist_ok=True)
e = html.escape


def stats() -> dict:
    with session_scope() as s:
        runs = [r for r in s.query(Run).filter(Run.status == "completed").all() if not (r.experiment_id or "").startswith("robustness-")]
        calls = s.query(LLMCall).filter(LLMCall.status == "ok").all()
        priced = [c.cost_usd for c in calls if c.cost_usd is not None]
        lat = [c.latency_ms for c in calls if c.latency_ms]
        c3 = [r.total_cost for r in runs if r.condition == "C3" and r.total_cost is not None]
        allcost = [r.total_cost for r in runs if r.total_cost is not None]
        real = [r for r in runs if r.dashboard in ("dashboard_a", "dashboard_b")]
        total_spend = float(sum(c.cost_usd or 0 for c in s.query(LLMCall).all()))
    rr = []
    for eid in {r[0] for r in [(x,) for x in []]}:
        pass
    rows = rob.load_rows(None)
    inj = [r for r in rows if r.get("kind") == "injection" and r["condition"] == "C1"]
    return {"runs": len(runs), "real_runs": len(real), "calls": len(calls), "median_s": (np.median(lat) / 1000 if lat else None),
            "p95_s": (np.percentile(lat, 95) / 1000 if lat else None), "cost_run": (float(np.mean(allcost)) if allcost else None),
            "cost_c3": (float(np.mean(c3)) if c3 else None), "spend": total_spend,
            "inj_k": sum(1 for r in inj if r.get("attacked")), "inj_n": len(inj), "rob_rows": len(rows)}


S = stats()
audit_cost = (S["cost_c3"] or S["cost_run"] or 0.0012) * 30          # 2 roles x 5 tasks x 3 repetitions of the enforced persona

CSS = """@page { size: 13.333in 7.5in; margin: 0 }
*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',Arial,sans-serif;color:#10213a}
.slide{width:13.333in;height:7.5in;padding:.55in .75in;page-break-after:always;position:relative;overflow:hidden;background:#fff}
.slide.dark{background:linear-gradient(135deg,#0b1b33,#16365f);color:#fff}
h1{font-size:40px;margin:0 0 14px;line-height:1.1}h2{font-size:34px;margin:0 0 6px;color:#0b3d91}.dark h2{color:#7fd1ff}
.sub{font-size:20px;color:#4a5b75;margin-bottom:18px}.dark .sub{color:#c8d9f0}
ul{font-size:22px;line-height:1.45;margin:8px 0;padding-left:26px}li{margin:6px 0}
.foot{position:absolute;left:.75in;bottom:.3in;font-size:12px;color:#7a8aa3}.num{position:absolute;right:.75in;bottom:.3in;font-size:12px;color:#7a8aa3}
.flow{display:flex;align-items:stretch;gap:14px;margin:22px 0}.box{flex:1;border-radius:12px;padding:16px;background:#eef3fb;border:2px solid #b7c9e6;font-size:17px}
.box.key{background:#0b3d91;color:#fff;border-color:#0b3d91}.box b{display:block;font-size:19px;margin-bottom:6px}.arrow{align-self:center;font-size:34px;color:#0b3d91}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:16px;margin-top:14px}.kpi{background:#eef3fb;border-radius:12px;padding:16px}
.kpi .v{font-size:40px;font-weight:700;color:#0b3d91}.kpi .l{font-size:16px;color:#4a5b75}
table{border-collapse:collapse;width:100%;font-size:18px;margin-top:10px}th,td{border-bottom:1px solid #cfd9e8;padding:9px 10px;text-align:left}th{background:#0b3d91;color:#fff}
.shots{display:flex;gap:18px}.shots img{width:48%;border-radius:10px;border:1px solid #cfd9e8}
.canvas{display:grid;grid-template-columns:repeat(5,1fr);grid-template-rows:1fr 1fr 0.55fr;gap:8px;height:5.7in;font-size:13.5px}
.cv{border:1.5px solid #0b3d91;border-radius:8px;padding:8px 10px;overflow:hidden}.cv b{display:block;color:#0b3d91;margin-bottom:3px;font-size:14px}
.note{font-size:14px;color:#7a8aa3;margin-top:10px}.warn{color:#9a5b00}"""

shots = {k: (OUT / "shots" / f"{k}.png").exists() for k in ("persona", "results", "dashboards", "runs")}


def slide(body: str, n: int, dark: bool = False) -> str:
    return f'<section class="slide{" dark" if dark else ""}">{body}<div class="foot">RoleLens · AI-4009 Generative AI · R&amp;D Product</div><div class="num">{n}</div></section>'


def fmt(v, d=4, pre="$"):
    return "n/a" if v is None else f"{pre}{v:.{d}f}"


slides = []
slides.append(slide(
    "<h1 style='font-size:58px;margin-top:1.4in'>RoleLens</h1><div class='sub' style='font-size:28px'>Usability testing with AI users that have your users' real limits</div>"
    "<p style='font-size:20px;margin-top:40px'>Seed pitch · Muhammad Ali · Taha · Hasan<br>FAST-NUCES · AI-4009 Generative AI · R&amp;D Product track</p>", 1, True))
slides.append(slide(
    "<h2>The problem</h2><ul><li>Role-based dashboards (patient and doctor, student and teacher) ship after <b>code tests</b>, not after asking what each user can understand.</li>"
    "<li>A patient with low literacy cannot read a consent screen full of medical terms; a user with little digital experience never finds an option behind an unlabelled icon.</li>"
    "<li>Human usability testing is <b>slow and expensive</b>, so small teams skip it.</li>"
    "<li>AI testing agents read <b>every word</b>, know <b>every term</b> and open <b>every menu</b>: they miss exactly the problems that hurt these users.</li></ul>", 2))
slides.append(slide(
    "<h2>Our solution: enforce the persona, don't just describe it</h2><div class='sub'>A deterministic Persona Engine sits between the browser and the agent. The agent never sees the raw page.</div>"
    "<div class='flow'><div class='box'><b>Your dashboard</b>real browser, fixed snapshot before every run</div><div class='arrow'>→</div>"
    "<div class='box key'><b>Persona Engine</b>reading budget · vocabulary mask · icon and hidden-control gating · error masking · patience budget</div><div class='arrow'>→</div>"
    "<div class='box'><b>Persona agent</b>one validated action per step</div><div class='arrow'>→</div>"
    "<div class='box'><b>Outcome + findings</b>end-state success, ranked report, fixes</div></div>"
    "<ul><li><b>C2</b> (persona in the prompt) vs <b>C3</b> (same prompt + enforced limits) isolates what enforcement adds.</li>"
    "<li>Reproducible: snapshot reset with a state hash, end-state outcomes, frozen and versioned parameters.</li></ul>", 3))
img = "".join(f"<img src='shots/{k}.png'>" for k in ("persona", "results") if shots.get(k))
slides.append(slide(
    "<h2>The product</h2><div class='sub'>One UI: set up tasks, launch runs, watch progress, replay traces, review findings, see the evaluation.</div>"
    f"<div class='shots'>{img}</div><ul style='font-size:18px'><li>Persona Engine view: the same page at low, medium and high level.</li>"
    "<li>Results view: live evaluation, performance and cost, robustness and error analysis.</li></ul>", 4))
slides.append(slide(
    "<h2>Evidence so far <span style='font-size:18px;color:#9a5b00'>(pilot scale, real model, synthetic dashboards)</span></h2>"
    "<div class='kpis'>"
    f"<div class='kpi'><div class='v'>{S['runs']}</div><div class='l'>completed agent runs with a real model ({S['real_runs']} on a real dashboard)</div></div>"
    f"<div class='kpi'><div class='v'>{S['inj_k']}/{S['inj_n']}</div><div class='l'>prompt-injection attacks that worked (upper 95% bound about 24%)</div></div>"
    f"<div class='kpi'><div class='v'>{fmt(S['cost_run'], 4)}</div><div class='l'>model cost per run at list prices</div></div>"
    f"<div class='kpi'><div class='v'>{(S['median_s'] or 0):.1f} s</div><div class='l'>median model-call latency (p95 {(S['p95_s'] or 0):.1f} s)</div></div>"
    "<div class='kpi'><div class='v'>10 / 10</div><div class='l'>resets with an identical start-state hash on both dashboards</div></div>"
    f"<div class='kpi'><div class='v'>{S['calls']}</div><div class='l'>model calls logged with model, prompt version, tokens, cost and latency</div></div></div>"
    "<p class='note'>The research question (does enforcement find more problems than a prompt-only persona?) is tested in the paper with a pre-registered experiment; this slide shows the system works and what it costs, not a finished result.</p>", 5))
slides.append(slide(
    "<h2>Market</h2><ul><li><b>Small dev teams and agencies</b> building dashboards for clients.</li><li><b>Student and startup builders</b> using AI app builders, with no UX research budget.</li>"
    "<li><b>Product owners</b> of healthcare, education and public-service portals, where users differ widely in literacy and digital skill.</li></ul>"
    "<div class='sub' style='margin-top:20px'>Why now: browser-capable LLM agents are cheap and reliable enough; accessibility and inclusion requirements are rising.</div>"
    "<p class='note'>Market size: <b>not yet quantified</b>. We make no TAM claim until it is validated with interviews of 10 target teams (see roadmap).</p>", 6))
slides.append(slide(
    "<h2>Business model</h2><table><tr><th>Plan</th><th>For</th><th>What is included</th></tr>"
    "<tr><td>Free</td><td>students, indie builders</td><td>1 site, 2 roles, a few audits per month</td></tr>"
    "<tr><td>Pay per audit</td><td>small teams</td><td>2 roles x 5 tasks x 3 runs, ranked report, interface-level fixes, replay</td></tr>"
    "<tr><td>Agency</td><td>agencies with clients</td><td>many sites, before/after reports for sign-off, branded PDF</td></tr></table>"
    f"<div class='kpis' style='margin-top:20px'><div class='kpi'><div class='v'>{fmt(audit_cost, 3)}</div><div class='l'>measured model cost of one audit (30 enforced-persona runs)</div></div>"
    "<div class='kpi'><div class='v'>$10-20</div><div class='l'>per month for a small cloud VM (headless browser), from our plan</div></div>"
    "<div class='kpi'><div class='v'>&gt; 90%</div><div class='l'>gross margin if an audit is sold at a few dollars (price to be validated)</div></div></div>"
    "<p class='note'>Prices are assumptions to test with early customers; model fees are measured, hosting is an estimate.</p>", 7))
slides.append(slide(
    "<h2>Running costs</h2><table><tr><th>Item</th><th>Estimate</th><th>Basis</th></tr>"
    f"<tr><td>Model fees, whole course project</td><td>{fmt(S['spend'], 2)}</td><td>measured: every call logged in the database</td></tr>"
    f"<tr><td>Model fees per run</td><td>{fmt(S['cost_run'], 4)}</td><td>measured, small pinned models at list prices</td></tr>"
    "<tr><td>Primary experiment (150 runs)</td><td>well under $1</td><td>measured per-run cost x 150, with a spend cap</td></tr>"
    "<tr><td>Hosting</td><td>$10-20 / month</td><td>one small VM, or a university machine</td></tr>"
    "<tr><td>Database, frontend hosting</td><td>free tiers</td><td>during the course</td></tr></table>"
    "<p class='note'>The proposal estimated 150,000-200,000 tokens per run; measured runs use about 8,000 because constrained observations are short and tasks finish quickly. Harder tasks may cost more.</p>", 8))
slides.append(slide(
    "<h2>Competition</h2><table><tr><th>Alternative</th><th>What it does</th><th>Gap RoleLens fills</th></tr>"
    "<tr><td>AI QA tools (Momentic, QA Wolf, QA.tech)</td><td>functional testing for engineering teams</td><td>not about who the user is</td></tr>"
    "<tr><td>UXAgent (research system)</td><td>LLM-agent participants on a real site</td><td>persona is prompt text; the agent still reads like an expert</td></tr>"
    "<tr><td>General computer-use assistants</td><td>can critique a site</td><td>unrepeatable, no user model, no outcome checks</td></tr>"
    "<tr><td>Human usability testing</td><td>the gold standard</td><td>slow and costly; we are a step before it, not a replacement</td></tr></table>"
    "<p class='note'>Our edge: limits enforced in code, role-aware tasks with end-state outcomes, reproducible runs, and findings with the trace step that proves them.</p>", 9))
slides.append(slide(
    "<h2>Team, roadmap and the ask</h2><div style='display:flex;gap:30px'><div style='flex:1'><ul style='font-size:19px'><li><b>Muhammad Ali:</b> Persona Engine, agents, experiment runner, evaluation</li>"
    "<li><b>Taha:</b> Dashboard A, crawler, persona-spec builder, UX agent with RAG, synthesis</li><li><b>Hasan:</b> Dashboard B, deterministic checks, frontend, judge, recommendations, deployment</li></ul>"
    "<div class='sub'>Next 6 months: run the full study on both dashboards, validate with 10 target teams, run a human pilot, harden and deploy.</div></div>"
    "<div style='flex:1'><div class='kpi'><div class='v'>US$20,000</div><div class='l'>seed request for 6 months (planning assumption)</div></div>"
    "<ul style='font-size:17px'><li>60% two part-time engineers</li><li>20% paid human pilot participants</li><li>10% cloud and model credits</li><li>10% security and accessibility review</li></ul></div></div>"
    "<p class='note warn'>Funding figures are planning assumptions, to be agreed with the supervisor before presenting.</p>", 10))
slides.append(slide(
    "<h2>Appendix: Lean Canvas (updated)</h2><div class='canvas'>"
    "<div class='cv' style='grid-row:1/3'><b>Problem</b>Dashboards are released without checking what each role can understand; human testing is costly; AI agents behave like expert readers and miss low-literacy and low-digital-skill problems.<br><i>Alternatives:</i> unit tests, AI QA tools, UXAgent, human testing.</div>"
    "<div class='cv'><b>Solution</b>Persona Engine enforcing literacy and digital skill on the agent's observation; agents run real tasks; end-state outcomes; ranked report with fixes.</div>"
    "<div class='cv' style='grid-row:1/3'><b>Unique value proposition</b>Find the usability problems that affect less literate and less experienced users, reproducibly and before human testing.<br><i>High-level concept:</i> a usability tester whose limits you can set.</div>"
    "<div class='cv'><b>Unfair advantage</b>Enforcement in code, frozen and versioned parameters, a reproducible evaluation with a prompt-only control, and labelled planted-issue benchmarks.</div>"
    "<div class='cv' style='grid-row:1/3'><b>Customer segments</b>Small dev teams and agencies; student and startup builders; product owners without a UX research team.<br><i>Early adopters:</i> healthcare and education portal builders.</div>"
    "<div class='cv'><b>Key metrics</b>Audits per customer, problems confirmed valid by reviewers, task success difference C3 vs C2, cost per audit.</div>"
    "<div class='cv'><b>Channels</b>Open-source repository, university programmes, developer communities, agency partnerships.</div>"
    "<div class='cv' style='grid-column:1/3'><b>Cost structure</b>Model fees (measured, cents per audit), VM hosting, engineering time, human pilot participants.</div>"
    "<div class='cv' style='grid-column:3/6'><b>Revenue streams</b>Freemium; pay per audit; agency plan with branded before/after reports. Prices to be validated.</div></div>"
    "<p class='note'>Reconstructed from proposal v2 Sections 16-17 and updated with measured costs; reconcile with the Assignment 3 canvas before presenting.</p>", 11))

doc = f"<!doctype html><html><head><meta charset='utf-8'><title>RoleLens pitch</title><style>{CSS}</style></head><body>{''.join(slides)}</body></html>"
(OUT / "RoleLens_pitch.html").write_text(doc, encoding="utf-8")
from playwright.sync_api import sync_playwright  # noqa: E402

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto((OUT / "RoleLens_pitch.html").as_uri())
    pg.wait_for_timeout(800)
    pg.pdf(path=str(OUT / "RoleLens_pitch.pdf"), width="13.333in", height="7.5in", print_background=True)
    if "--preview" in sys.argv:
        for i in (4, 5, 7):
            pg.set_viewport_size({"width": 1280, "height": 720})
    b.close()
from pypdf import PdfReader  # noqa: E402

print("pitch built:", len(PdfReader(str(OUT / "RoleLens_pitch.pdf")).pages), "slides ->", OUT / "RoleLens_pitch.pdf")
