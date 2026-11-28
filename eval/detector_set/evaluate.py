"""Measure the dead-control probe on the labelled detector set (H2 "done when").

Run from the repo root:  python -m eval.detector_set.evaluate [--window-ms 3000]
Writes eval/detector_set/results.json and prints precision/recall for dead and broken controls.
"""
import argparse
import json
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

from backend.app.services.deterministic_checks.probe import probe_page

HERE = Path(__file__).parent


class Handler(SimpleHTTPRequestHandler):
    def do_POST(self):  # analytics beacon endpoint
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_):
        pass


def prf(labels, results, kind, verdict):
    pred = {r["selector"] for r in results if r["verdict"] == verdict}
    gold = {f"#{l['id']}" for l in labels if l["kind"] == kind}
    tp = len(pred & gold)
    return {"precision": tp / len(pred) if pred else None, "recall": tp / len(gold) if gold else 1.0,
            "tp": tp, "predicted": len(pred), "gold": len(gold)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-ms", type=int, default=3000)
    ap.add_argument("--page", default="controls.html", help="controls_noisy.html adds a ticking clock")
    args = ap.parse_args()

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(HERE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/{args.page}"
    labels = json.loads((HERE / "labels.json").read_text())

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        results, findings = probe_page(ctx, url, window_ms=args.window_ms)
        browser.close()
    server.shutdown()

    by_sel = {r["selector"]: r for r in results}
    rows, correct = [], 0
    for l in labels:
        r = by_sel.get(f"#{l['id']}", {"verdict": "not_found", "signals": []})
        ok = r["verdict"] in l["expected"]
        correct += ok
        rows.append({**l, "verdict": r["verdict"], "signals": r.get("signals", []), "ok": ok})
    tricky_flagged_dead = [r["id"] for r in rows if r["kind"] in ("working", "silent") and r["verdict"] == "candidate_dead"]
    summary = {"controls": len(labels), "exact_match": correct / len(labels),
               "dead": prf(labels, results, "dead", "candidate_dead"),
               "broken": prf(labels, results, "broken", "broken"),
               "working_flagged_dead": tricky_flagged_dead, "window_ms": args.window_ms}
    (HERE / f"results{args.page[8:-5]}.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1))
    print(json.dumps(summary, indent=1))
    for r in rows:
        if not r["ok"]:
            print("MISS", r["id"], r["kind"], "->", r["verdict"], r["signals"])


if __name__ == "__main__":
    main()
