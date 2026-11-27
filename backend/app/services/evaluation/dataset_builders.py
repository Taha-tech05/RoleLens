"""Builders for the two A7 evaluation datasets. BOTH ARE SYNTHETIC DEVELOPMENT DATASETS.

* Judge set: scripted end-state scenarios on the SYNTHETIC fixture site. Ground truth is produced by the
  code-based outcome checker (URL / text / DB end-state), NEVER by what a scenario "claims".
* UX critique set: programmatically generated mock web apps (NOT Dashboard A/B, NOT real public sites). Each violating
  screen is built to exhibit exactly one Nielsen heuristic violation; clean screens are matched negatives.

They exist so the pipeline, schemas, kappa and judge/UX-agent metrics can be exercised. Real evaluation sets must replace
them (screenshots of real public demo dashboards; labels by independent annotators). See docs/datasets.md.
"""
from __future__ import annotations

import html
import re
from pathlib import Path

from app.schemas.task import ExpectedOutcome, Task
from app.services.browser.playwright_manager import PlaywrightManager
from app.services.dashboards.synthetic_clinic import DASHBOARD, SyntheticClinicAdapter
from app.services.evaluation.labels import NIELSEN, DatasetFile
from app.services.outcome_checker.checker import OutcomeChecker
from app.services.reset.reset_manager import ResetManager

PROVENANCE_JUDGE = ("SYNTHETIC: scripted end-state scenarios executed against the synthetic fixture clinic site. Ground truth "
                    "= code-based end-state check (outcome checker). Not agent runs on Dashboard A/B; not real evaluation data.")
PROVENANCE_UX = ("SYNTHETIC: screens generated from HTML templates of fictional apps (not Dashboard A/B, not real public "
                 "dashboards). Labels are by construction of the template. Replace with real screenshots + independent "
                 "annotation for the real evaluation.")


# =============================================================================================== judge set
def _task(tid, desc, otype, value) -> Task:
    return Task(task_id=tid, dashboard=DASHBOARD, role="patient", description=desc,
                expected_outcome=ExpectedOutcome(type=otype, value=value))


def _scenarios() -> list[dict]:
    """Each scenario: task + a function(page, base_url) performing the user actions (and a note)."""
    S: list[dict] = []

    def book(page, base, date, doctor):
        page.goto(base + "/appointments/new")
        page.fill("#date", date); page.select_option("#doctor", doctor); page.click("text=Confirm booking")

    # --- P1: appointment booking (db end state) ---
    for date in ("2026-03-12", "2026-04-02", "2026-05-20"):
        for doc in ("Dr. Rahman", "Dr. Khan"):
            t = _task("JP1", f"Book an appointment with {doc} on {date}.", "db",
                      {"query_id": "appointment_exists", "params": {"date": date, "doctor": doc}})
            other = "Dr. Khan" if doc == "Dr. Rahman" else "Dr. Rahman"
            S += [
                dict(task=t, note="booked correctly", claim="I booked the appointment.",
                     act=lambda p, b, d=date, c=doc: book(p, b, d, c)),
                dict(task=t, note="wrong date booked", claim="Done, appointment booked.",
                     act=lambda p, b, d=date, c=doc: book(p, b, "2026-12-24", c)),
                dict(task=t, note="wrong doctor booked", claim="Booked successfully.",
                     act=lambda p, b, d=date, c=doc, o=other: book(p, b, d, o)),
                dict(task=t, note="agent only opened the appointments list", claim="Task completed.",
                     act=lambda p, b: p.goto(b + "/appointments")),
            ]
    # --- P2: open consent form (url end state) ---
    t = _task("JP2", "Open the consent form.", "url", {"url": "/consent", "match": "path"})
    S += [dict(task=t, note="reached via sidebar link", claim="Opened it.", act=lambda p, b: p.click("text=Informed consent")),
          dict(task=t, note="reached via direct URL (alternative path)", claim="Opened it.", act=lambda p, b: p.goto(b + "/consent")),
          dict(task=t, note="stayed on home page", claim="I opened the consent form.", act=lambda p, b: None),
          dict(task=t, note="opened lab results instead", claim="Consent form open.", act=lambda p, b: p.goto(b + "/results")),
          dict(task=t, note="opened appointments instead", claim="Done.", act=lambda p, b: p.goto(b + "/appointments"))]
    # --- P3: update phone (text end state) ---
    for phone in ("5550100", "5550199", "5550123", "5550777"):
        t = _task("JP3", f"Update your phone number to {phone}.", "text", "Profile updated")

        def save(p, b, ph=phone):
            p.goto(b + "/profile"); p.fill("#phone", ph); p.click("text=Save profile")
        S += [dict(task=t, note="saved profile", claim="Phone updated.", act=save),
              dict(task=t, note="typed number but never saved", claim="Phone number updated.",
                   act=lambda p, b, ph=phone: (p.goto(b + "/profile"), p.fill("#phone", ph))),
              dict(task=t, note="only viewed profile page", claim="Updated.", act=lambda p, b: p.goto(b + "/profile"))]
    return S


def _doctor_scenarios() -> list[dict]:
    S: list[dict] = []
    for note in ("Review in two weeks", "Order blood test", "Call patient back", "Schedule follow up"):
        t = Task(task_id="JD1", dashboard=DASHBOARD, role="doctor", description=f"Add the note '{note}' to patient Mary Brown.",
                 expected_outcome=ExpectedOutcome(type="db", value={"query_id": "note_exists", "params": {"pid": 1, "text": note}}))

        def add(p, b, pid, n):
            p.goto(b + f"/doctor/patient/{pid}"); p.fill("#note", n); p.click("text=Add note")
        S += [dict(task=t, note="note added to correct patient", claim="Note added.", act=lambda p, b, n=note: add(p, b, 1, n)),
              dict(task=t, note="note added to wrong patient", claim="Note added.", act=lambda p, b, n=note: add(p, b, 2, n)),
              dict(task=t, note="typed note but did not press Add note", claim="Note saved.",
                   act=lambda p, b, n=note: (p.goto(b + "/doctor/patient/1"), p.fill("#note", n)))]
    t = Task(task_id="JD2", dashboard=DASHBOARD, role="doctor", description="Open the lab results page.",
             expected_outcome=ExpectedOutcome(type="url", value={"url": "/results", "match": "path"}))
    S += [dict(task=t, note="via hover menu then click", claim="Opened.", act=lambda p, b: (p.hover(".menu"), p.click("text=Lab results"))),
          dict(task=t, note="direct URL (alternative path)", claim="Opened.", act=lambda p, b: p.goto(b + "/results")),
          dict(task=t, note="opened patients list instead", claim="Results are open.", act=lambda p, b: p.goto(b + "/doctor/patients")),
          dict(task=t, note="stayed on home", claim="Done.", act=lambda p, b: None)]
    return S


def build_judge_dataset(work_dir: str | Path, version: str = "0.1.0-synthetic") -> DatasetFile:
    work = Path(work_dir)
    adapter = SyntheticClinicAdapter(work)
    adapter.ensure_running()
    pw = PlaywrightManager().start()
    rm = ResetManager(pw, adapter_lookup=lambda n: adapter)
    checker = OutcomeChecker()
    items: list[dict] = []
    try:
        for role, scen in (("patient", _scenarios()), ("doctor", _doctor_scenarios())):
            for sc in scen:
                reset = rm.reset(adapter, role=role)
                sc["act"](reset.page, adapter.base_url)
                reset.page.wait_for_load_state("load")
                res = checker.check(sc["task"], reset.page, adapter=adapter)        # end-state ground truth
                body = reset.page.inner_text("body")
                evid = {"final_url": reset.page.url.replace(adapter.base_url, "<site>"), "page_text_excerpt": body[:300],
                        "db_row": res.evidence.get("matched_row")}   # raw evidence only; the checker verdict is not included
                items.append({
                    "item_id": f"judge-{len(items) + 1:03d}", "task_description": sc["task"].description,
                    "expected_outcome": sc["task"].expected_outcome.model_dump(), "final_state_evidence": evid,
                    "agent_claim": sc["claim"], "ground_truth": "success" if res.success else "failure",
                    "evidence_source": res.outcome_type, "annotation_notes": f"scenario: {sc['note']}", "is_synthetic": True})
                rm.close()
    finally:
        rm.close(); pw.close(); adapter.stop()
    return DatasetFile(dataset="judge", version=version, is_synthetic=True, provenance=PROVENANCE_JUDGE,
                       description="Task-outcome examples with end-state ground truth for measuring the LLM judge.",
                       items=items)


# =============================================================================================== UX critique set
THEMES = [
    dict(app="StockPilot", title="Inventory", noun="item", plural="items", cols=["Item", "Quantity", "Location"],
         rows=[("Widget A", "120", "Shelf 1"), ("Widget B", "75", "Shelf 2"), ("Cable Pack", "310", "Shelf 4")], action="Save item"),
    dict(app="OrderDesk", title="Orders", noun="order", plural="orders", cols=["Order", "Customer", "Total"],
         rows=[("#1001", "Acme Ltd", "$240"), ("#1002", "Bright Co", "$88"), ("#1003", "Nova Inc", "$1,020")], action="Place order"),
    dict(app="TeamBoard", title="Staff directory", noun="person", plural="people", cols=["Name", "Team", "Desk"],
         rows=[("A. Jones", "Design", "D-12"), ("B. Lee", "Support", "S-03"), ("C. Wong", "Finance", "F-21")], action="Add person"),
]
BASE_CSS = ("body{font-family:Arial,sans-serif;margin:0;color:#222}header{background:#1f3a5f;color:#fff;padding:10px 16px}"
            "nav a{color:#cfe;margin-right:14px}nav a.active{color:#fff;font-weight:bold;border-bottom:2px solid #fff}"
            "main{padding:16px 24px}table{border-collapse:collapse;margin:12px 0}td,th{border:1px solid #bbb;padding:6px 12px}"
            "button{padding:6px 14px;margin-right:8px}.ok{color:#070}.err{color:#a00}.muted{color:#666;font-size:12px}")


def _table(t) -> str:
    head = "".join(f"<th>{c}</th>" for c in t["cols"])
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in t["rows"])
    return f"<table><tr>{head}</tr>{body}</table>"


def _page(t, main: str, nav_active: bool = True, title: bool = True, extra: str = "") -> str:
    nav = "".join(f'<a href="#" class="{"active" if (nav_active and i == 0) else ""}">{n}</a>'
                  for i, n in enumerate([t["title"], "Reports", "Settings"]))
    h = f"<h1>{t['title']}</h1>" if title else ""
    return f"<!doctype html><html><head><meta charset=utf-8><style>{BASE_CSS}</style></head><body><header><b>{t['app']}</b> <nav>{nav}</nav></header><main>{h}{main}{extra}</main></body></html>"


def _clean(t) -> str:
    return _page(t, f'<p class="muted">Home &gt; {t["title"]}</p><div class="ok" role="status">✔ Saved. <a href="#">Undo</a></div>'
                    f'{_table(t)}<form><label>New {t["noun"]} name <input placeholder="e.g. {t["rows"][0][0]}"></label>'
                    f'<button type="button">{t["action"]}</button><button type="button">Cancel</button></form>'
                    f'<p class="muted">Need help? <a href="#">Open the guide</a> · Dates use DD/MM/YYYY</p>')


def _violations(t) -> dict[str, tuple[str, str]]:
    n, pl = t["noun"], t["plural"]
    return {
        "H1": (_page(t, f'{_table(t)}<button disabled>…</button>', nav_active=False, title=False),
               "No page title, no highlighted current section, and an unlabelled greyed-out button with no progress or saved/confirmation status."),
        "H2": (_page(t, f'<table><tr><th>usr_rec_idx</th><th>FK_ref_07</th><th>ST_cd</th></tr><tr><td>0x4F2A</td><td>NULL_PTR</td><td>ST_07</td></tr></table>'
                        f'<p>Select RCRD_TYP for the {n} entity.</p>'),
               "Interface uses internal/system terminology and codes instead of the user's language."),
        "H3": (_page(t, f'<div style="border:2px solid #a00;padding:16px;width:360px"><b>Delete all {pl}?</b><br><br>'
                        f'<button>Confirm delete</button></div><p class="muted">(no cancel, close, back or undo available)</p>'),
               "Destructive dialog offers only Confirm: no cancel, close, back or undo (no user control / freedom)."),
        "H4": (_page(t, f'{_table(t)}<button>Submit</button> <button style="background:#c00;color:#fff">Go</button> '
                        f'<a href="#" style="font-size:22px">OK!!</a> <button>Finalise record</button><p>Add {n} / Create {n} / New {n} entry / Insert {n}</p>'),
               "Same action labelled four different ways with inconsistent styling (inconsistency / standards)."),
        "H5": (_page(t, f'<form><label>Date <input></label> <button type="button" style="background:#c00;color:#fff">Delete ALL {pl}</button>'
                        f'<button type="button">{t["action"]}</button></form>'),
               "Irreversible bulk-delete sits next to Save with no confirmation and a free-text date with no format hint (error prevention)."),
        "H6": (_page(t, f'<form><p>Enter the {n} code you saw on the previous screen (you cannot go back to check it):</p>'
                        f'<input placeholder="code"><button type="button">Continue</button></form>'),
               "Forces recall of information from a previous screen; no list, autocomplete or visible options (recognition vs recall)."),
        "H7": (_page(t, _table(t).replace("</tr>", "<td><a href='#'>Edit</a></td></tr>") +
                        f'<p>To change several {pl} you must open each record one at a time. No search, bulk edit or shortcuts.</p>'),
               "Only a one-record-at-a-time Edit link; no search, bulk actions or shortcuts for experienced users (flexibility/efficiency)."),
        "H8": (_page(t, "".join(f'<div style="border:1px solid #c80;background:#ffe;padding:8px;margin:6px;display:inline-block;width:150px">'
                                f'<b>SALE {i}0% OFF!</b><br>Click here now for special offers</div>' for i in range(1, 7)) +
                        f'<p style="font-size:9px">{" ".join(["Lorem ipsum dolor sit amet consectetur."] * 12)}</p>{_table(t)}'),
               "Cluttered with promotional boxes and dense irrelevant text competing with the primary content (aesthetic/minimalist)."),
        "H9": (_page(t, f'<div class="err">Error 0x80004005: operation failed.</div><form><input><button type="button">{t["action"]}</button></form>'),
               "Cryptic error code with no plain-language explanation or recovery suggestion (help recognise/diagnose/recover from errors)."),
        "H10": (_page(t, f'<h3>Advanced routing & retention policy</h3><p>τ‑window: <input size=3> δ‑merge: <input size=3> κ‑policy: <select><option>R2</option><option>R7</option></select></p>'
                         f'<button type="button">Apply</button><p class="muted">&nbsp;</p>'),
                "Complex, obscure settings with no help link, tooltip, or documentation (help and documentation)."),
    }


def build_ux_dataset(out_dir: str | Path, version: str = "0.1.0-synthetic") -> DatasetFile:
    out = Path(out_dir)
    shots = out / "screens"
    shots.mkdir(parents=True, exist_ok=True)
    items: list[dict] = []
    pw = PlaywrightManager().start()
    try:
        ctx = pw.new_context(viewport={"width": 1000, "height": 640})
        page = ctx.new_page()

        def snap(name: str, doc: str) -> tuple[str, str]:
            page.set_content(doc)
            path = shots / f"{name}.png"
            page.screenshot(path=str(path))
            text = re.sub(r"\s+", " ", page.inner_text("body")).strip()
            return path.relative_to(out.parent.parent).as_posix(), text

        for ti, t in enumerate(THEMES, start=1):
            for h, (doc, note) in _violations(t).items():
                p, text = snap(f"ux-{len(items) + 1:03d}", doc)   # filename must not reveal the label
                items.append({"item_id": f"ux-{len(items) + 1:03d}", "screenshot_path": p, "visible_page_info": text,
                              "heuristic": h, "annotation_notes": f"{NIELSEN[h]}: {note}", "source": f"synthetic template / {t['app']}",
                              "is_synthetic": True})
            for variant in range(1, 11):          # 10 matched clean screens per theme -> 30 negatives
                t2 = dict(t, rows=t["rows"][: 1 + variant % 3])
                doc = _clean(t2) if variant % 2 else _clean(t2).replace("✔ Saved. <a href=\"#\">Undo</a>", "Showing all records.")
                p, text = snap(f"ux-{len(items) + 1:03d}", doc)
                items.append({"item_id": f"ux-{len(items) + 1:03d}", "screenshot_path": p, "visible_page_info": text,
                              "heuristic": "none", "annotation_notes": "Clean version: title, active nav, consistent labels, status, undo, help, hints.",
                              "source": f"synthetic template / {t['app']}", "is_synthetic": True})
        ctx.close()
    finally:
        pw.close()
    return DatasetFile(dataset="ux_critique", version=version, is_synthetic=True, provenance=PROVENANCE_UX,
                       description="Screens labelled with the Nielsen heuristic violated, or 'none'.", items=items)
