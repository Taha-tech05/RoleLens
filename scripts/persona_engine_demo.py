"""Persona Engine demonstration (A4 7.10): the same synthetic page at low / medium / high, saved for inspection."""
import json

from _boot import ROOT, boot

boot()
from playwright.sync_api import sync_playwright  # noqa: E402

from app.services.persona_engine.config import default_config  # noqa: E402
from app.services.persona_engine.demo import DEMO_HTML  # noqa: E402
from app.services.persona_engine.engine import PersonaEngine  # noqa: E402

cfg = default_config()
out = ROOT / "eval" / "results" / "persona_engine_demo"
out.mkdir(parents=True, exist_ok=True)
(out / "demo_page.html").write_text(DEMO_HTML, encoding="utf-8")
results = {}
md = ["# Persona Engine demo (synthetic page, development fixture)\n", f"config version: `{cfg.version}`\n"]
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.set_content(DEMO_HTML)
    pg.screenshot(path=str(out / "demo_page.png"))
    views = [("low", None), ("medium", None), ("medium_after_hover_on_settings_icon", "#gear"), ("high", None)]
    for name, hover in views:
        lvl = name.split("_")[0]
        eng = PersonaEngine(cfg, lvl, lvl)
        if hover:  # medium: tooltip text appears only after a hover action on that element
            first = eng.observe(pg, 1, 35).observation
            gear = next(e.id for e in first.elements if e.visible_text == "[icon]")
            pg.hover(hover)
            eng.record_action("hover", gear, True)
        o = eng.observe(pg, 2 if hover else 1, 35)
        results[name] = o.observation.model_dump()
        md += [f"\n## {name}\n", "Text blocks:", *[f"- {t}" for t in o.observation.text_blocks], "\nElements:",
               *[f"- `{e.id}` {e.role}: {e.visible_text!r} masked={e.masked} {e.properties or ''}" for e in o.observation.elements]]
        pg.mouse.move(900, 700)
    b.close()
(out / "observations.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
(out / "observations.md").write_text("\n".join(md), encoding="utf-8")
print("\n".join(md))
print("\nsaved to", out)
