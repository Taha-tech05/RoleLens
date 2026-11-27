"""Synthetic Persona Engine demo page (DEVELOPMENT FIXTURE - not a teammate dashboard) + preview helper."""
from __future__ import annotations

from app.services.persona_engine.config import PersonaEngineConfig, default_config
from app.services.persona_engine.engine import PersonaEngine

DEMO_HTML = """<!doctype html><html><head><title>Persona Engine demo</title><style>
.menu{position:relative;display:inline-block}
.menu .dropdown{display:none;position:absolute;background:#eee;padding:4px}
.menu:hover .dropdown{display:block}
</style></head><body>
<h1>Patient Portal Overview</h1>
<p>Your anticoagulant dosage requires periodic titration and monitoring of hypertension, and the clinic
will review your prognosis and contraindication list during every scheduled consultation so that all
treatment decisions remain consistent with the informed consent you provided earlier this year.</p>
<label for="n">Full name</label><input id="n" type="text" placeholder="Your name">
<button id="save">Save details</button>
<button id="gear" aria-label="Open settings panel" title="Settings"><svg width="14" height="14"><circle cx="7" cy="7" r="6"/></svg></button>
<span class="menu"><button id="more">More</button>
  <span class="dropdown"><a href="#results" id="results-link">View lab results</a></span></span>
<button id="help" data-tooltip="Contact the help desk">Help</button>
<div role="alert" class="error">Request failed: ERR_CONNECTION_RESET (HTTP 502). Please check your internet connection and try again.
  at app.service.save (service.js:88:12)</div>
</body></html>"""


def preview_html(html: str, levels: list[str], cfg: PersonaEngineConfig | None = None) -> dict:
    """Run the engine over `html` at each level. Returns {level: {observation, debug}}."""
    from playwright.sync_api import sync_playwright
    cfg = cfg or default_config()
    out: dict = {}
    for lv in levels:
        if lv not in ("low", "medium", "high"):
            raise ValueError(f"bad level {lv!r}")
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(html)
        for lv in levels:
            eng = PersonaEngine(cfg, lv, lv)
            res = eng.observe(page, step=1, global_budget=cfg.global_step_budget)
            out[lv] = {"observation": res.observation.model_dump(), "debug": res.debug}
        b.close()
    return out
