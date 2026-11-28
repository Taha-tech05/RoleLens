"""Run all deterministic checks on a list of pages and write findings JSON.

  python -m app.services.deterministic_checks.run URL [URL ...] [--storage-state role.json] [--role student] [--out findings.json]

--storage-state is a Playwright storage-state file for a logged-in test account (the crawler will produce
these; for a quick manual one see --login).
--login USER:PASS logs into a CourseHub-style form at <origin>/login first (test accounts only).
"""
import argparse
import json
import urllib.request
from urllib.parse import urlparse

from playwright.sync_api import Error as PWError, sync_playwright

from .page_checks import check_axe, check_flow_page
from .probe import WINDOW_MS, probe_page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--storage-state")
    ap.add_argument("--login", help="USER:PASS for a /login form on the same origin")
    ap.add_argument("--role", default="")
    ap.add_argument("--window-ms", type=int, default=WINDOW_MS)
    ap.add_argument("--out", default="findings.json")
    ap.add_argument("--api", help="backend base URL, e.g. http://localhost:8000: also POST findings to /findings")
    args = ap.parse_args()

    findings, controls = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}, storage_state=args.storage_state)
        if args.login:
            user, pw = args.login.split(":", 1)
            u = urlparse(args.urls[0])
            page = ctx.new_page()
            page.goto(f"{u.scheme}://{u.netloc}/login")
            page.fill("input[name=username]", user)
            page.fill("input[name=password]", pw)
            page.click("button[type=submit]")
            page.wait_for_load_state()
            page.close()
        for url in args.urls:
            try:  # one unreachable page must not lose the other pages' results
                findings += check_flow_page(ctx, url, role=args.role)
                findings += check_axe(ctx, url, role=args.role)
                results, found = probe_page(ctx, url, window_ms=args.window_ms, role=args.role)
            except PWError as exc:
                print(f"skipped {url}: {str(exc).splitlines()[0]}")
                continue
            findings += found
            controls += [{**r, "page": url} for r in results]
        browser.close()

    with open(args.out, "w", encoding="utf-8") as f:
        json.dump({"findings": findings, "controls": controls}, f, indent=1)
    if args.api:
        req = urllib.request.Request(args.api.rstrip("/") + "/findings", data=json.dumps(findings).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"posted {len(findings)} findings to {args.api} (HTTP {resp.status})")
    by = {}
    for x in findings:
        by[x["issue_type"]] = by.get(x["issue_type"], 0) + 1
    print(f"{len(controls)} controls probed, {len(findings)} findings: {by} -> {args.out}")


if __name__ == "__main__":
    main()
