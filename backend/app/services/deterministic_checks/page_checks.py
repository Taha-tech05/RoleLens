"""Page-level deterministic checks (H2): broken flows and axe-core accessibility rules."""
from pathlib import Path

from playwright.sync_api import BrowserContext, Error as PWError

from .common import INIT_JS, finding

AXE_JS = Path(__file__).with_name("vendor") / "axe.min.js"  # axe-core 4.10.2, MPL-2.0
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]
IMPACT_SEVERITY = {"critical": 4, "serious": 3, "moderate": 2, "minor": 1}


def check_flow_page(ctx: BrowserContext, url: str, *, role: str = "", task_id: str = "", run_id: str = "") -> list[dict]:
    """HTTP 4xx/5xx, redirect loops, console errors on load, and dead-end pages with no way out."""
    ctx.add_init_script(INIT_JS)
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    common = dict(source="detector", category="functional", url=url, element="page", role=role,
                  task_id=task_id, run_id=run_id)
    out = []
    try:
        response = page.goto(url, wait_until="load")
    except PWError as exc:
        kind = "redirect_loop" if "TOO_MANY_REDIRECTS" in str(exc) else "load_failure"
        page.close()
        return [finding(severity=4, issue_type=kind, evidence={"error": str(exc).splitlines()[0]}, **common)]
    if response is not None and response.status >= 400:
        out.append(finding(severity=4, issue_type="http_error", evidence={"status": response.status}, **common))
    if errors:
        out.append(finding(severity=3, issue_type="console_error", evidence={"errors": errors[:5]}, **common))
    if page.evaluate("() => window.__rlCandidates().length") == 0:
        out.append(finding(severity=3, issue_type="dead_end",
                           evidence={"reason": "no visible, enabled control or link on the page"}, **common))
    page.close()
    return out


def check_axe(ctx: BrowserContext, url: str, *, role: str = "", task_id: str = "", run_id: str = "") -> list[dict]:
    """Automated WCAG rules via axe-core. Partial coverage only; never a compliance claim (proposal 12.4)."""
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    page.add_script_tag(path=str(AXE_JS))
    result = page.evaluate("tags => axe.run(document, { runOnly: { type: 'tag', values: tags } })", AXE_TAGS)
    page.close()
    out = []
    for v in result["violations"]:
        for node in v["nodes"]:
            out.append(finding(
                source="axe", category="accessibility", severity=IMPACT_SEVERITY.get(v["impact"], 2),
                issue_type=f"axe:{v['id']}", url=url, element=" ".join(map(str, node["target"])),
                role=role, task_id=task_id, run_id=run_id,
                evidence={"rule": v["id"], "help": v["help"], "help_url": v["helpUrl"], "wcag_tags":
                          [t for t in v["tags"] if t.startswith("wcag")], "html": node["html"][:200],
                          "note": "Automated check; automated tools cover only part of WCAG."}))
    return out
