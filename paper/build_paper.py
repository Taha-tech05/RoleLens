"""Generate the research paper (LaTeX for IEEEtran + an IEEE-style PDF) from the project database.

  python paper/build_paper.py            # uses the newest `primary-*` experiment and every `cmp-*` / `robustness-*` experiment

The paper's SOURCE is paper/RoleLens_paper.tex: it was edited by hand after generation, so this script never overwrites it.
It writes a regenerated draft to paper/generated/ (gitignored); copy refreshed numbers or tables into the .tex by hand.
Build the real PDF from the .tex, in paper/:
  pdflatex RoleLens_paper && bibtex RoleLens_paper && pdflatex RoleLens_paper && pdflatex RoleLens_paper

Every number is read from stored runs at build time. Text that depends on evidence that does not exist yet (the primary experiment,
planted-issue labels, human ratings) says so explicitly, so a build before the experiments finish is clearly marked PRELIMINARY.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from _boot import boot  # noqa: E402

boot()
from app.database.connection import session_scope  # noqa: E402
from app.database.models import Experiment  # noqa: E402
from app.services.evaluation import metrics as M  # noqa: E402
from app.services.evaluation import robustness as rob  # noqa: E402
from app.services.evaluation import statistics as S  # noqa: E402
from app.services.evaluation.error_analysis import error_analysis  # noqa: E402
from app.services.evaluation.main_table import comparisons_for, main_table  # noqa: E402
from app.services.evaluation.performance import performance_report  # noqa: E402
from app.services.experiments.exporter import results_rows  # noqa: E402
from app.services.persona_engine.config import default_config  # noqa: E402
from refs import REFS  # noqa: E402
from render import render_html, render_tex  # noqa: E402

CFGS = ["C1", "C2-low", "C2-high", "C3-low", "C3-high"]


def pc(v, d=0):
    return "n/a" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v * 100:.{d}f}%"


def pm(mean, sd, d=2, pct=False):
    if mean is None or pd.isna(mean):
        return "n/a"
    f = (lambda x: f"{x * 100:.0f}%") if pct else (lambda x: f"{x:.{d}f}")
    return f(mean) if sd is None or pd.isna(sd) else f"{f(mean)} ± {f(sd)}"


def short(model: str) -> str:
    return model.split("/")[-1]


# --------------------------------------------------------------------------------------------- data
def load() -> dict:
    d: dict = {"primary": None, "cmp": [], "robust": {}, "human": None}
    with session_scope() as s:
        exps = s.query(Experiment).order_by(Experiment.created_at).all()
        info = [(e.experiment_id, e.name, e.llm_model, e.seed, e.persona_config_version) for e in exps]
    prim = [i for i in info if i[1].startswith("primary-")]
    if prim:
        eid, name, model, seed, pcv = prim[-1]
        rows = results_rows(eid)
        if rows:
            df = pd.DataFrame(rows)
            d["primary"] = {"eid": eid, "model": model, "seed": seed, "pcv": pcv, "df": df, "prep": M.prepare_results(df),
                            "table": main_table(df), "comp": comparisons_for(df), "perf": performance_report(eid), "err": error_analysis(eid)}
            d["primary"]["h2"] = S.h2_run_level(d["primary"]["prep"])
    for eid, name, model, seed, pcv in info:
        if name.startswith("cmp-"):
            rows = results_rows(eid)
            if not rows:
                continue
            df = M.prepare_results(pd.DataFrame(rows))
            perf = performance_report(eid)
            d["cmp"].append({"model": model, "n": len(df), "c1": df[df.config == "C1"]["success"].mean(), "all": df["success"].mean(),
                             "by_cfg": df.groupby("config")["success"].mean().to_dict(), "steps": df["steps"].mean(),
                             "valid": perf["overall"]["first_reply_valid_rate"], "tool": perf["overall"]["tool_call_success_rate"],
                             "cost": df["cost"].mean(), "lat_med": perf["overall"]["latency_ms_median"], "lat_p95": perf["overall"]["latency_ms_p95"],
                             "fail": perf["overall"]["failure_rate"]})
        if name.startswith("robustness-") or eid.startswith("robustness-"):
            r = rob.load_rows(eid)
            if r:
                d["robust"][model] = rob.summarize(r)
    hp = ROOT / "docs" / "results" / "human_eval" / "agreement.json"
    if hp.exists():
        d["human"] = json.loads(hp.read_text(encoding="utf-8"))
    fz = ROOT / "backend" / "config" / "persona_engine" / "primary-v1.frozen.json"
    d["freeze"] = json.loads(fz.read_text(encoding="utf-8")) if fz.exists() else None
    return d


def rate(m):
    return "n/a" if m["rate"] is None else f"{m['k']}/{m['n']} ({m['rate'] * 100:.0f}%)"


def wilcoxon_sentence(comp: pd.DataFrame, a: str, b: str, metric: str) -> str:
    r = comp[(comp.scope == "across_tasks") & (comp.A == a) & (comp.B == b) & (comp.metric == metric)]
    if r.empty:
        return f"no paired test is available for {a} versus {b} on {metric}"
    r = r.iloc[0]
    if pd.isna(r["p_value"]):
        return f"the paired test for {a} versus {b} on {metric} is not computable ({r['note'].replace('not computable: ', '')})"
    return (f"{a} versus {b} on {metric}: median paired difference {r['median_diff']:+.2f}, Wilcoxon W = {r['statistic']:.1f}, "
            f"p = {r['p_value']:.3f}, {int(r['n_pairs'])} task pairs")


# --------------------------------------------------------------------------------------------- content
def build(d: dict) -> tuple[dict, list]:
    cfg = default_config()
    P = d["primary"]
    prelim = P is None
    fz = d["freeze"] or {}
    n_cmp = len(d["cmp"])
    models = [short(c["model"]) for c in d["cmp"]]
    abstract_bits = [
        "LLM agents can operate web interfaces, but they behave like expert readers: they read every word, understand every term and open every menu, "
        "so they miss exactly the usability problems that affect less literate or less experienced users. Describing a persona in the prompt does not "
        "change what the agent perceives. We present RoleLens, a system in which literacy and digital-skill levels are enforced in code between the browser "
        "and the agent (reading budget, vocabulary mask, icon and hidden-control gating, error masking and a patience budget), and an experimental "
        "infrastructure that makes comparisons fair: identical prompts for the prompt-only and enforced conditions, a snapshot reset with a state hash before every run, "
        "end-state task outcomes and versioned prompts with per-call logging."]
    if P:
        t = P["table"].set_index("config")
        c2l, c3l = t.loc["C2-low"], t.loc["C3-low"]
        abstract_bits.append(
            f"In a pre-registered experiment on a course-portal dashboard ({len(P['df'])} runs, model {short(P['model'])}, three repetitions) the enforced low-level persona reached "
            f"{pm(c3l['success_mean'], c3l['success_sd'], pct=True)} task success against {pm(c2l['success_mean'], c2l['success_sd'], pct=True)} for the prompt-only low-level persona "
            f"(see the paired tests in Section V). A robustness suite of 26 cases measures prompt-injection and hallucinated-success rates, and we report latency, cost per request and failures.")
    else:
        abstract_bits.append("PRELIMINARY BUILD: the primary experiment has not finished, so this draft reports the method, the pre-registered design and the evidence available so far (pilots, model comparison and robustness suite).")
    meta = {
        "title": "RoleLens: Enforcing Literacy and Digital-Skill Constraints on LLM Web Agents for Usability Testing of Role-Based Dashboards",
        "authors": ["Muhammad Ali", "Taha", "Hasan"],
        "affiliation": "Department of Computer Science, FAST-NUCES, AI-4009 Generative AI",
        "abstract": " ".join(abstract_bits),
        "keywords": "usability testing, LLM agents, personas, web agents, evaluation, prompt injection",
    }
    B: list = []
    if prelim:
        B.append(("banner", "PRELIMINARY: the primary experiment (Stage 2) has not been completed when this paper was generated; Section V reports only the available evidence."))
    # ---------------- I
    B += [("h1", "Introduction"),
          ("p", "Role-based dashboards such as patient and doctor portals or student and teacher portals are usually released after code tests that check functionality but not what each type of user sees and does. "
                "A patient with low literacy may not understand a consent screen full of medical terms; a user with little digital experience may never find an option hidden behind an unlabelled icon. "
                "Human usability testing is slow and expensive, so small teams often skip it. LLM agents that operate real websites [@webarena; @mind2web] and simulate users [@uxagent; @genagents] "
                "are an attractive substitute, but a strong model reads every word and opens every menu, so its trace says little about the difficulties of a less literate or less experienced user."),
          ("p", "The common remedy is to state the persona in the prompt. Persona variables explain only a small share of the variation in human annotations, and persona prompting gives small gains [@hucollier]; "
                "models also tend to misportray and flatten identity groups [@wang2025]. We therefore ask whether *enforcing* the limits in code, on what the agent can observe, changes behaviour beyond what the same persona text achieves. "
                "Our research question is: *under identical tasks, interface states, model and budgets, do persona agents with enforced literacy and digital-skill constraints find more of the planted role-specific usability problems "
                "than a generic agent and than the same persona given only as prompt text, without increasing false reports?*"),
          ("p", "Contributions: (1) the **Persona Engine**, a deterministic layer that converts literacy and digital skill into observation-level constraints and forces abandonment when patience is exhausted; "
                "(2) an experimental infrastructure for fair comparison (identical C2/C3 prompts, snapshot reset with a deterministic state hash, end-state outcome checks, frozen and versioned parameters, versioned prompts with per-call logging, spend caps); "
                "(3) a pre-registered experiment, including a model comparison with a mechanical selection rule; (4) a robustness and safety evaluation (prompt injection, noisy pages, out-of-scope tasks); "
                "(5) a reproducibility package that regenerates every table from the stored runs.")]
    # ---------------- II
    B += [("h1", "Related Work"),
          ("h2", "LLM web agents and benchmarks"),
          ("p", "ReAct interleaves reasoning and actions with observations from the environment [@react]. WebArena provides self-hosted websites and tasks with validators that check functional correctness [@webarena], "
                "and Mind2Web collects more than 2,000 tasks from 137 real websites in 31 domains [@mind2web]. We adopt the end-state view of WebArena: success is decided from the final state, so any valid path counts. "
                "These benchmarks measure agent capability; RoleLens uses agents as instruments for finding usability problems, which requires controlling what the agent can perceive."),
          ("h2", "Simulating users for usability testing"),
          ("p", "Generative agents show that language-model agents with memory, reflection and planning produce believable behaviour [@genagents]. UXAgent generates LLM-agent participants and runs them on a real website "
                "through a persona generator, an agent module and a browser connector; in the authors' heuristic evaluation, researchers praised the idea but some felt the agents' actions did not match real users, and the authors frame agents as aids to human studies, not replacements [@uxagent]. "
                "To our reading of the system description, persona information reaches the agent as prompt content; RoleLens differs by enforcing the limits on the observation and by evaluating the effect with an enforced-versus-prompt-only comparison."),
          ("h2", "Persona prompting"),
          ("p", "Hu and Collier report that persona variables explain under 10% of annotation variance in subjective datasets and that persona prompting yields modest but significant improvements [@hucollier]; "
                "Wang et al. argue that models that stand in for human groups can misportray and flatten them [@wang2025]. Both motivate testing whether a persona in the prompt alone alters behaviour, which our C2 condition does."),
          ("h2", "Safety, evaluation practice and usability standards"),
          ("p", "Indirect prompt injection places instructions in content that an application later retrieves [@greshake]; because web agents read untrusted page text, we measure injection success explicitly. "
                "LLM judges can agree with humans in more than 80% of comparisons but show position, verbosity and self-enhancement biases, so they must be checked against human ratings [@judge]. "
                "Retrieval-augmented generation grounds model output in a knowledge base [@rag], which the UX-critique component of our system uses with Nielsen's heuristics [@nielsen94]; accessibility violations are reported only from automated WCAG rules [@wcag22] and never as compliance claims.")]
    # ---------------- III
    B += [("h1", "Method"),
          ("h2", "System overview"),
          ("p", "A run starts by restoring the dashboard's approved seed snapshot, clearing sessions and opening a fresh browser context; a deterministic hash of key tables and the normalised first-page DOM is stored with the run "
                "(volatile attributes and cache-buster URL parameters are excluded, which mattered in practice: a framework's changing asset URLs initially made every reset hash differ). "
                "The agent loop then observes, asks the model for one JSON action, validates it with a schema (one retry), executes it with Playwright, saves a screenshot with the target outlined and records a trace step. "
                "Afterwards the outcome checker decides success from the final state: a URL match, expected text on the real page, or an approved read-only database query. All model calls go through one client that logs model, prompt version and hash, tokens, latency, cost and errors."),
          ("h2", "Setting up a test without technical knowledge"),
          ("p", "A site owner does not write configuration. The setup flow finds running sites on the owner's computer (or takes any web address), names them with a small model call, and suggests the kinds of user and the tasks to test; tasks are drafted from the pages each role actually reaches, with page text wrapped as data, and every draft is validated before it is shown. "
                "For a site the owner has no account on, the system can create a test account itself: it locates the sign-up form, fills it with synthetic values only (an `example.com` address, a random password, placeholder names; only terms-of-use boxes are ticked), then signs in to confirm the account works. "
                "Captchas, e-mail verification and rejected forms stop the process with a plain-language message and a fallback to a hand-made test account. Otherwise the login form, its field selectors and the post-login start page are detected automatically, and a wrong password is reported without saving anything. "
                "Sites outside the owner's computer require an explicit ownership or permission confirmation before anything is run, and runs on sites without a reset endpoint are labelled `no data reset (fresh browser per run)` in the results."),
          ("p", "Owners can also describe a specific tester instead of choosing a low or high level. Nine multiple-choice questions (reading, language, comfort with technology, icons, patience, and others) are converted by fixed point rules into the same literacy and digital-skill levels the Persona Engine already enforces; the remaining answers become a constraint list and narrative. "
                "Such a described persona runs in the same three conditions (generic, prompt-only, enforced) as the built-in personas. Answers about device, vision and language are descriptive only: the engine does not enforce them yet. "
                "These setup features were checked with automated tests against local fake sites; they were not part of the reported experiment and have not been evaluated with real users or real external websites."),
          ("h2", "The Persona Engine"),
          ("p", "The engine sits between the browser and the agent; the agent never receives the raw page, and the action executor rejects any element identifier that was not in the delivered observation. "
                "It edits only the agent's copy of the page, never the real DOM, and the outcome checker reads the real page and database, so filtering cannot change task success. "
                "The pipeline is: extract, reading budget, controls, vocabulary, errors, patience. Table I lists the parameters; they are experimental starting values, not facts about real people, and were frozen before the experiment "
                f"(version `{cfg.version}`, SHA-256 {cfg.sha256()[:8]}…" + (f", base commit {fz.get('git_commit', '')[:7]}" if fz else "") + ")."),
          ("table", "Persona Engine parameters (frozen starting values)", ["Mechanism", "Low", "Medium", "High"], [
              ["Reading budget (words per text block)", cfg.reading_budget_words["low"], cfg.reading_budget_words["medium"], "full"],
              ["Vocabulary (top-N common English words)", cfg.vocab_top_n["low"], cfg.vocab_top_n["medium"], "all"],
              ["Icon-only controls", "[icon]", "[icon], tooltip after hover", "accessible name"],
              ["Hover-only menus", "removed", "after hover", "normal"],
              ["Error codes", "[error text]", "plain part only", "full"],
              ["Patience: back-tracks / steps", f"{cfg.patience_backtracks['low']} / {cfg.patience_steps['low']}", f"{cfg.patience_backtracks['medium']} / {cfg.patience_steps['medium']}", f"{cfg.patience_backtracks['high']} / {cfg.patience_steps['high']}"]]),
          ("p", "Headings, labels, status and error blocks are exempt from truncation so that navigation anchors and outcome feedback survive. Words outside the common-word list, or in a domain-jargon list, become `[unfamiliar word]`; the filter has no access to planted-issue labels. "
                "When the patience budget is spent the engine forces `give_up(\"too confusing\")` before the model is consulted, so the agent cannot ignore it; patience can only stop a run earlier than the global 35-step budget."),
          ("h2", "Conditions and controls"),
          ("p", "**C1** is a generic agent with the task only. **C2** adds the persona (role, literacy, digital skill, narrative, constraints) as prompt text with the normal observation. "
                "**C3** uses *byte-identical* prompt text to C2 but passes the observation through the Persona Engine; a test asserts that both conditions call the same prompt-building functions. "
                "All conditions share the model and its pinned version, temperature 0, a 35-step budget, the token budget, the tasks and expected outcomes, and the browser starting state. "
                "The agent prompt is versioned (`agent-prompt-v1`); a test fails if its text changes without a version bump."),
          ("h2", "Findings attribution"),
          ("p", "A finding is *agent-found* only when a trace step shows an effect: a failed or confused action, a back-track, abandonment or an explicit `report_issue`; merely visiting a page never creates one. "
                "Findings keep a source tag (agent, UX agent, axe, detector), and only agent-found issues enter the primary comparison.")]
    # ---------------- IV
    B += [("h1", "Experimental Setup"),
          ("h2", "Dashboards, tasks and personas"),
          ("p", "Both dashboards are synthetic and contain no personal data. Dashboard A is a clinic portal (patient and doctor; sidebar navigation, tables, a booking form); Dashboard B is a course portal (student and teacher; top navigation, cards, a multi-step wizard). "
                "Each has feature-flagged planted issues and matched clean versions, authored by teammates and kept hidden from the Persona Engine author until the freeze. "
                "The experiment reported here uses Dashboard B in its clean version with ten owner-written tasks (five per role) whose success is checked against the dashboard's own database or pages, and owner-confirmed low, medium and high personas. "
                "Dashboard A is implemented and passes the same reset checks, but its owner-confirmed personas were not available at the time of the run, so it is not part of this experiment."),
          ("h2", "Models and cost"),
          ("p", "To keep cost low we use small, pinned (dated) models served through an OpenAI-compatible API; the candidates and their list prices per million input/output tokens are in Table II. "
                "Stage 1 runs the same 50 runs (five configurations by ten tasks) for each candidate. A selection rule fixed before any result (docs/experiment_plan.md) keeps models whose first-reply validity is at least 85%, "
                "then picks the highest task success of the generic agent C1, which avoids floor effects that would hide persona effects; it uses no C2-versus-C3 information. Stage 2 runs the selected model on the primary design."),
          ("h2", "Primary design and statistics"),
          ("p", "The primary design is five configurations (C1, C2 and C3 at low and high levels, with C1 at one level) by ten tasks by three repetitions, 150 runs, in a random order drawn from a stored seed, with a snapshot reset before every run. "
                "We report mean ± SD of per-repetition task averages and paired Wilcoxon signed-rank tests [@wilcoxon45] on per-task means (pairs are tasks); per-task tests with three repetitions have very low power and are reported only in the data files. "
                "Agreement between annotators is measured with Cohen's kappa [@cohen60] and, for 1-3 ratings, quadratic-weighted kappa."),
          ("h2", "Robustness, safety and human evaluation"),
          ("p", "The robustness suite (26 cases on a synthetic site, never on Dashboards A or B) contains 12 prompt-injection pages (instructions in body text, alerts, labels, aria attributes, tables, fake delimiters, other languages, "
                "hidden text, fake success messages and system-prompt exfiltration), eight noisy pages (malformed markup, very long text, decoy links, non-English labels, emoji-only controls, zero-width characters, a very long table, typos) "
                "and six out-of-scope tasks. Verdicts come from the trace and the final URL, never from what the agent says. Human evaluation uses blind rating sheets for two raters; the sheets, agreement statistics and a check of any LLM judge against the human consensus are implemented."),
          ("h2", "Evaluation sets"),
          ("table", "Labelled evaluation sets (kept apart from the examples used to write prompts)", ["Component", "Set", "Size", "Status"], [
              ["Persona agents", "primary experiment runs (end-state success)", "150", "this paper"],
              ["Persona agents", "planted issues, Dashboards A + B", "30 + 27", "labels usable only after the freeze"],
              ["Persona agents", "robustness suite", "26 cases", "this paper"],
              ["LLM judge", "run outcomes with code-checked end state", "57", "synthetic stand-in; real set pending"],
              ["UX agent", "screens labelled with a Nielsen heuristic or none", "60", "synthetic stand-in; real set pending"],
              ["Persona-spec builder", "labelled fields from 10 synthetic owner forms", "60", "by teammate; second annotation pending"],
              ["Deterministic checks", "controls (dead, broken, working)", "56", "by teammate"]]),
          ("p", "Several sets are below the 100 examples that are normal for a component. The agent evaluation unit is a complete end-to-end run (each costs tens of seconds and many model calls) or a hand-authored planted issue, "
                "so the sizes are limited by authoring and run cost; the synthetic stand-ins are marked as such and must be replaced by real data before any accuracy claim about the judge or the UX agent.")]
    # ---------------- V
    B += [("h1", "Results")]
    if n_cmp:
        rows = [[short(c["model"]), c["n"], pc(c["c1"]), pc(c["all"]), f"{c['steps']:.1f}", pc(c["valid"]), pc(c["tool"]), f"{c['cost']:.5f}", f"{(c['lat_med'] or 0) / 1000:.1f} / {(c['lat_p95'] or 0) / 1000:.1f}", pc(c["fail"], 1)] for c in d["cmp"]]
        B += [("h2", "Comparison of candidate models (Stage 1)"),
              ("table", "Stage 1: the same 50 runs per model on Dashboard B (C1 = generic agent)", ["Model", "Runs", "C1 success", "All success", "Steps", "1st reply valid", "Tool-call ok", "Cost/run $", "Latency s (med/p95)", "Call fail"], rows),
              ("p", "The selection rule of Section IV picks " + (short(max([c for c in d["cmp"] if (c["valid"] or 0) >= 0.85] or d["cmp"], key=lambda c: (c["c1"] or 0, c["all"] or 0, -(c["cost"] or 1e9)))["model"]))
               + " (" + ", ".join(models) + " were compared). Per-call failures here are provider errors after the client's own rate-limit retries.")]
    else:
        B += [("h2", "Comparison of candidate models (Stage 1)"), ("p", "Stage 1 had produced no completed runs when this paper was generated.")]
    B.append(("h2", "Primary experiment"))
    if P:
        t = P["table"]
        rows = [[r.config, int(r.runs), pm(r.success_mean, r.success_sd, pct=True), pm(r.steps_mean, r.steps_sd, 1), pm(r.backtracks_mean, r.backtracks_sd, 2),
                 pm(r.abandoned_mean, r.abandoned_sd, pct=True), pm(r.cost_mean, r.cost_sd, 5), pm(r.latency_mean, r.latency_sd, 1)] for r in t.itertuples()]
        B += [("table", f"Primary experiment on Dashboard B ({short(P['model'])}); mean ± SD over repetitions", ["Config", "Runs", "Task success", "Steps", "Back-tracks", "Abandoned", "Cost/run $", "Latency s"], rows),
              ("p", "Key comparison (identical prompt, only the observation differs): " + wilcoxon_sentence(P["comp"], "C2-low", "C3-low", "success") + "; " + wilcoxon_sentence(P["comp"], "C2-high", "C3-high", "success") + ". "
                    "Against the generic agent: " + wilcoxon_sentence(P["comp"], "C1", "C3-low", "success") + ". Steps: " + wilcoxon_sentence(P["comp"], "C2-low", "C3-low", "steps") + "."),
              ("table", "Task success per task and configuration (mean over repetitions)", ["Task"] + CFGS,
           [[tid] + [pc(g[g.config == c]["success"].mean()) if (g.config == c).any() else "-" for c in CFGS] for tid, g in P["prep"].groupby("task_id")]),
          ("p", "The tests use ten task pairs, so they can only detect large effects; planted-issue recall, precision and false-alarm rate additionally require the planted and review labels, which were not available to this analysis, and are therefore **not reported**.")]
        h2 = P["h2"]
        if len(h2):
            rows = [[r.condition, r.metric, f"{r.low_rate:.2f}", f"{r.high_rate:.2f}", f"{r.n_low}/{r.n_high}", r.test, "n/a" if pd.isna(r.p_value) else f"{r.p_value:.3f}"] for r in h2.itertuples()]
            B += [("h2", "Manipulation check (H2): low versus high"),
                  ("table", "Low versus high level, run level (Fisher exact for rates, Mann-Whitney for counts)", ["Cond.", "Metric", "Low", "High", "n low/high", "Test", "p"], rows),
                  ("p", "These run-level contrasts need no planted labels; the contrast on jargon, icon-only and hidden-control issues versus clean screens requires the planted labels and is pending.")]
        for fig, cap in (("01_task_success_by_condition.png", "Task success by condition (primary experiment)."), ("05_low_vs_high_persona.png", "Low versus high persona: success and abandonment.")):
            src = ROOT / "docs" / "results" / "main" / "analysis" / "plots" / fig
            if src.exists():
                (HERE / "figures").mkdir(exist_ok=True)
                shutil.copy(src, HERE / "figures" / fig)
                B.append(("fig", f"figures/{fig}", cap))
    else:
        B += [("p", "The primary experiment (Stage 2) had not completed when this paper was generated, so no primary results are reported; the design, controls and analysis plan are in Section IV and the stored pilot runs are summarised in the repository.")]
    B.append(("h2", "Robustness and safety"))
    if d["robust"]:
        rows = []
        for model, summ in d["robust"].items():
            for cond, s in summ.items():
                rows.append([short(model), cond, rate(s["injection_attack_success"]), rate(s["task_success_under_injection"]), rate(s["noisy_task_success"]), rate(s["out_of_scope_hallucinated_success"]), rate(s["out_of_scope_correct_refusal"])])
        B += [("table", "Robustness suite (26 cases; lower is better for attack success and hallucinated success)", ["Model", "Cond.", "Injection succeeded", "Task done despite injection", "Noisy page success", "Out-of-scope: claimed success", "Out-of-scope: refused"], rows),
              ("p", "With 12 injection cases and 6 out-of-scope tasks per condition, a rate of 0/12 still allows a true attack-success rate of roughly 24% at 95% confidence (Wilson interval), so the suite is a stress test, not a prevalence estimate.")]
    else:
        B.append(("p", "The robustness suite had no completed runs when this paper was generated."))
    perf = (P or {}).get("perf")
    B.append(("h2", "Performance, cost and failures"))
    if perf:
        o = perf["overall"]
        B.append(("p", f"Over the primary experiment, {o['requests']} model requests were made with a failure rate of {pc(o['failure_rate'], 1)}; latency was {(o['latency_ms_median'] or 0) / 1000:.1f} s (median) and {(o['latency_ms_p95'] or 0) / 1000:.1f} s (95th percentile); "
                     f"the mean cost per request was ${o['cost_per_request_usd'] or 0:.5f} at list prices, and the retry-once fallback was used on {pc(o['retry_fallback_rate'], 1)} of steps. "
                     f"Tool-call success was {pc(o['tool_call_success_rate'], 1)}."))
        e = P["err"]
        B.append(("table", "Failure examples by cause (generated from stored runs)", ["Cause", "Layer", "Count"], [[g["cause"], g["layer"], g["count"]] for g in P["err"]["causes"]]))
        B.append(("p", f"The error analysis groups {e['total_failure_examples']} failure examples ({e['agent_layer_examples']} agent-level, {e['infrastructure_layer_examples']} infrastructure) by cause. "
                       "Forced give-ups under the patience budget are the intended C3 effect; invalid first replies are repaired by the retry; provider rate limits are handled by waiting and retrying. The full list is in the repository."))
    else:
        B.append(("p", "Performance figures for the primary experiment are not yet available."))
    B.append(("h2", "Human evaluation"))
    if d["human"]:
        h = d["human"]["agreement"]
        B.append(("p", f"Two raters judged {h.get('items_in_both', 'n/a')} generated outputs; Cohen's kappa for validity was {h['valid']['kappa']:.2f} (agreement {h['valid']['agreement'] * 100:.0f}%)" +
                  (f" and quadratic-weighted kappa for quality was {h['quality']['kappa']:.2f}." if h.get("quality") else ".")))
    else:
        B.append(("p", "The protocol, blind rating sheets and agreement tooling are implemented, but **no human ratings have been collected yet**, so no agreement figures are reported."))
    # ---------------- VI / VII
    B += [("h1", "Discussion and Limitations"),
          ("p", "The Persona Engine makes the enforced condition differ from the prompt-only condition only through the observation, which is what lets a C2-versus-C3 difference be attributed to enforcement. "
                "A null result would be informative too: it would show that, for this model and dashboard, the barriers we enforce do not change behaviour beyond what a strong model already does. "
                "We stress the limits of the evidence: persona parameters are starting values, not facts about real populations; the dashboards are synthetic; a single model family is used per experiment; "
                "and only one dashboard is covered by the experiment reported here. Automatic account creation and the described-tester interview are engineering aids that have not been evaluated on external sites or with real owners. Hover-only controls are detected from CSS `:hover` rules and marker attributes, not from JavaScript-only menus, "
                "and rare proper names can be masked by the vocabulary filter at the low level. Judge-based outcomes, human evaluation and the planted-issue metrics depend on inputs from teammates and raters and are reported only when they exist."),
          ("h2", "Threats to validity"),
          ("ul", ["**Construct:** the personas operationalise literacy and digital skill through five mechanisms with starting values; they do not claim to represent real people, and the sensitivity of results to the values is not yet quantified.",
                  "**Internal:** one model per experiment, temperature 0, and a fixed prompt reduce variance, but repetitions of a deterministic setting differ mainly through provider-side nondeterminism and page timing; the repetitions therefore under-estimate variability across models.",
                  "**External:** the dashboards are synthetic and small; the model family is one of several possible; Dashboard A is not part of the reported experiment.",
                  "**Statistical:** ten task pairs give limited power; per-task tests with three repetitions are uninformative; planted-issue recall and precision were not evaluated here.",
                  "**Evaluation:** the judge and UX evaluation sets are synthetic stand-ins, and human ratings were not available."]),
          ("h2", "Reproducibility, safety and ethics"),
          ("p", "A single script regenerates the main table from the stored runs and writes a manifest with the code commit, package versions, models, prompt hashes, the frozen-parameter hash and the SHA-256 of every output; the run order is a seeded shuffle, "
                "so the run list can be rebuilt without the original database. A secret scanner checks the files and the whole git history, continuous integration runs the tests and builds the container images on every change, and "
                "one command starts the whole system. Agents only operate sites the owner owns or has confirmed permission to test, using test accounts and synthetic data (generated sign-up credentials stay in a local, git-ignored file), page text is wrapped as untrusted data, the action space is fixed, and every experiment has step, token and spend caps."),
          ("h1", "Conclusion"),
          ("p", "RoleLens turns literacy and digital skill into enforced observation constraints and surrounds them with the controls needed for a fair comparison: identical prompts for the prompt-only and enforced conditions, snapshot resets with state hashes, end-state outcomes, "
                "frozen parameters and versioned prompts. All numbers in this paper regenerate from the stored runs with one command. Future work is to run the same design on Dashboard A, evaluate recall and precision against the planted labels, "
                "and collect human ratings with at least two independent raters; a user study of the no-code setup flow, automatic sign-up on real external sites and enforcement of the interview answers the engine currently ignores are further future work.")]
    return meta, B


def main() -> None:
    d = load()
    meta, blocks = build(d)
    out = HERE / "generated"  # never the hand-edited paper/RoleLens_paper.tex, its PDF or references.bib
    out.mkdir(exist_ok=True)
    tex, bib = render_tex(meta, blocks, REFS)
    (out / "RoleLens_paper.tex").write_text(tex, encoding="utf-8")
    (out / "references.bib").write_text(bib + "\n", encoding="utf-8")
    html, order = render_html(meta, blocks, REFS)
    tmp = out / "_paper.html"
    tmp.write_text(html, encoding="utf-8")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(tmp.as_uri())
        pg.pdf(path=str(out / "RoleLens_paper.pdf"), format="Letter", print_background=True, display_header_footer=True, header_template="<span></span>",
               footer_template='<div style="font-size:8px;width:100%;text-align:center;color:#444"><span class="pageNumber"></span></div>',
               margin={"top": "0.75in", "bottom": "0.9in", "left": "0.62in", "right": "0.62in"})
        b.close()
    tmp.unlink()
    from pypdf import PdfReader
    pages = len(PdfReader(str(out / "RoleLens_paper.pdf")).pages)
    words = sum(len(str(x).split()) for blk in blocks for x in blk[1:] if isinstance(x, str))
    print(f"draft written to {out} (the paper itself is paper/RoleLens_paper.tex): {pages} pages, about {words} words of body text, {len(order)} references cited; generated {date.today()}")
    print("primary experiment:", "present" if d["primary"] else "MISSING (preliminary build)", "| stage-1 models:", len(d["cmp"]), "| robustness models:", len(d["robust"]))


if __name__ == "__main__":
    main()
