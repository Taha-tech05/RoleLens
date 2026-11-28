"""Build the detector evaluation set (H2): one page of labelled controls + labels.json.

Kinds: working (visible effect), silent (works, but no visible feedback; must NOT be called dead),
dead (no effect at all), broken (throws or hits a failing endpoint). Ids c01.. match labels.json.
Run: python eval/detector_set/build.py
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
controls = []  # (kind, html-with-{id})


def add(kind, html, n=1):
    for _ in range(n):
        controls.append((kind, html))


# --- working: visible effect ---
for k in range(1, 5):
    add("working", f'<a id="{{id}}" href="#s{k}">Jump to section {k}</a>')
for k in range(1, 4):
    add("working", f'<a id="{{id}}" href="page2.html?from={k}">Open details {k}</a>')
add("working", '<button id="{id}" onclick="this.textContent = \'Shown\'">Show more</button>', 4)
add("working", '<button id="{id}" aria-expanded="false" onclick="toggle(this)">Filters</button>'
               '<div class="panel" hidden>Filter options</div>', 3)
add("working", '<button id="{id}" onclick="this.classList.toggle(\'active\')">Star</button>', 2)
add("working", '<label><input id="{id}" type="checkbox"> Remember me</label>', 2)
add("working", '<button id="{id}" onclick="alert(\'Saved\')">Save (alert)</button>', 2)
add("working", '<a id="{id}" href="page2.html" target="_blank">Open in new tab</a>')
add("working", '<a id="{id}" href="data:text/plain,hello" download="hello.txt">Download file</a>')
add("working", '<button id="{id}" onclick="document.getElementById(\'q\').focus()">Search</button>', 2)

# --- silent / delayed but working (tricky): must not be flagged dead ---
add("working", '<button id="{id}" onclick="setTimeout(() => toast(\'Saved\'), 2000)">Save (toast after 2 s)</button>', 3)
add("working", '<button id="{id}" onclick="fetch(\'ok.json\').then(() => setTimeout(() => this.textContent = \'Loaded\', 1500))">'
               'Load (delayed)</button>', 2)
add("silent", '<button id="{id}" onclick="navigator.clipboard.writeText(\'link\')">Copy link</button>', 2)
add("silent", '<button id="{id}" onclick="navigator.sendBeacon(\'beacon\', \'x\')">Track</button>', 2)
add("silent", '<button id="{id}" onclick="localStorage.setItem(\'pref\', \'yes\')">Save preference</button>')

# --- dead ---
add("dead", '<button id="{id}">Submit</button>', 3)
add("dead", '<div id="{id}" class="fake-btn">Continue</div>', 3)
add("dead", '<a id="{id}" href="#">Learn more</a>', 3)
add("dead", '<a id="{id}" href="javascript:void(0)">Settings</a>', 2)
add("dead", '<button id="{id}" onclick="event.preventDefault()">Apply</button>', 2)
add("dead", '<span id="{id}" role="button" class="fake-btn">Next</span>')

# --- broken ---
add("broken", '<button id="{id}" onclick="null.go()">Export</button>', 4)
add("broken", '<button id="{id}" onclick="openWizard()">Start wizard</button>', 2)
add("broken", '<button id="{id}" onclick="fetch(\'missing-endpoint\')">Sync</button>', 2)

EXPECTED = {"working": ["working"], "silent": ["missing_feedback", "working"],
            "dead": ["candidate_dead"], "broken": ["broken"]}

rows, labels = [], []
for n, (kind, html) in enumerate(controls, 1):
    cid = f"c{n:02d}"
    rows.append(f'<div class="cell">{html.replace("{id}", cid)}</div>')
    labels.append({"id": cid, "kind": kind, "expected": EXPECTED[kind]})

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Detector set</title>
<style>
  body {{ font: 15px system-ui, sans-serif; margin: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }}
  .cell {{ border: 1px solid #ccc; padding: 8px; }}
  .fake-btn {{ display: inline-block; cursor: pointer; background: #1f5fbf; color: #fff; padding: 4px 10px; }}
  .active {{ background: gold; }}
  #toast {{ position: fixed; top: 8px; right: 8px; background: #222; color: #fff; padding: 6px 12px; }}
  section {{ height: 500px; border-top: 1px solid #eee; }}
</style></head>
<body>
<h1>Detector evaluation set</h1>
<p>Search <input id="q"> Saved preference: <span id="pref"></span></p>
<div class="grid">
{chr(10).join(rows)}
</div>
<section id="s1">Section 1</section><section id="s2">Section 2</section>
<section id="s3">Section 3</section><section id="s4">Section 4</section>
<script>
  document.getElementById('pref').textContent = localStorage.getItem('pref') || 'none';
  function toggle(b) {{ const open = b.getAttribute('aria-expanded') === 'true';
    b.setAttribute('aria-expanded', String(!open)); b.nextElementSibling.hidden = open; }}
  function toast(msg) {{ const t = document.createElement('div'); t.id = 'toast'; t.textContent = msg;
    document.body.append(t); }}
</script>
</body></html>
"""
(HERE / "controls.html").write_text(page, encoding="utf-8")
# Same controls on a page with a ticking clock: background noise must not hide real effects.
clock = '<p>Time: <span id="clock"></span></p><script>setInterval(() => clock.textContent = Date.now(), 500)</script>'
(HERE / "controls_noisy.html").write_text(page.replace("</body>", clock + "</body>"), encoding="utf-8")
(HERE / "page2.html").write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Details</title>'
                                 '</head><body><h1>Details</h1><a href="controls.html">Back</a></body></html>',
                                 encoding="utf-8")
(HERE / "ok.json").write_text("{}", encoding="utf-8")
(HERE / "labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
counts = {k: sum(1 for l in labels if l["kind"] == k) for k in EXPECTED}
print(f"{len(labels)} controls: {counts}")
