"""Dead-control probe (H2). Rules: proposal section 12.1.

Each visible, enabled, clickable-looking element is clicked on a freshly loaded page, then we wait for
network idle plus a window (default 3 s) and record signals:
  visible: URL/hash/history change, DOM mutation, screenshot change, focus or scroll change,
           new tab, dialog, download
  silent:  network request, clipboard write, state that only shows after a reload
Verdicts:
  broken            console error or uncaught exception during the click
  obstructed        the element could not be clicked (covered by another element)
  missing_feedback  only silent signals: it works but the user sees nothing
  candidate_dead    no signal on two attempts (the second after a reload); needs reviewer confirmation
  working           at least one visible signal
"""
import io
import re
from urllib.parse import urlparse

from PIL import Image, ImageChops
from playwright.sync_api import BrowserContext, Error as PWError, Page

from .common import INIT_JS, finding

WINDOW_MS = 3000
PIXEL_MIN = 50  # changed pixels that count as a visible change (a ticked checkbox is ~100)
DESTRUCTIVE = re.compile(r"\b(delete|remove|log ?out|sign ?out|pay|purchase|unsubscribe|deactivate)\b", re.I)
VISIBLE_SIGNALS = {"url", "history", "dom", "screenshot", "focus", "scroll", "popup", "dialog", "download", "state",
                   "validation"}
# A submit button in a form with invalid required fields only shows the browser's validation bubble.
BLOCKED_BY_VALIDATION_JS = "e => !!(e.form && e.type === 'submit' && !e.form.checkValidity())"
# Form-control state that changes without a DOM mutation (checked, value, open).
STATE_JS = "e => [e.checked, e.value, e.open, e.selectedIndex].join('|')"


def _strip_empty_hash(url: str) -> str:
    # href="#" only appends an empty fragment; treat it as no navigation (classic dead link).
    return url[:-1] if url.endswith("#") else url


def _changed_pixels(a: bytes, b: bytes) -> int:
    ia, ib = Image.open(io.BytesIO(a)).convert("RGB"), Image.open(io.BytesIO(b)).convert("RGB")
    if ia.size != ib.size:
        return ia.size[0] * ia.size[1]
    return ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v else 0).histogram()[255]


def _load(page: Page, url: str) -> None:
    page.goto(url, wait_until="load")
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except PWError:
        pass


def _lines(page: Page) -> list[str]:
    return page.evaluate("document.body.innerText").splitlines()


def _stable(lines: list[str], noisy: set[int]) -> list[str]:
    return [line for k, line in enumerate(lines) if k not in noisy]


def page_noise(page: Page, window_ms: int) -> set[str]:
    """Signals that fire with no click at all (clocks, polling, animations); ignored for this page."""
    page.evaluate("() => { window.__rl.mutations = 0; }")
    requests = []
    on_request = lambda r: requests.append(r)  # Playwright cannot wrap builtin methods like list.append
    page.on("request", on_request)
    a = page.screenshot()
    page.wait_for_timeout(window_ms)
    b = page.screenshot()
    page.remove_listener("request", on_request)
    noisy = set()
    if requests:
        noisy.add("network")
    if page.evaluate("() => window.__rl.mutations"):
        noisy.add("dom")
    if _changed_pixels(a, b) > 0:
        noisy.add("screenshot")
    return noisy


def _attempt(page: Page, ctx: BrowserContext, index: int, window_ms: int) -> dict:
    """Click candidate `index` once and return the signals observed."""
    el = page.evaluate_handle("i => window.__rlCandidates()[i]", index).as_element()
    if el is None:
        return {"signals": set(), "errors": [], "missing": True}
    el.scroll_into_view_if_needed()
    # Focus and hover first so focus rings and hover styles are already in the "before" screenshot.
    el.evaluate("e => { e.focus({ preventScroll: true }); window.__rlFocusBefore = e; }")
    el.hover()
    before = {"url": _strip_empty_hash(page.url), "history": page.evaluate("history.length"),
              "scroll": page.evaluate("[scrollX, scrollY]"), "shot": page.screenshot(),
              "state": el.evaluate(STATE_JS)}
    page.evaluate("() => { window.__rl.mutations = 0; window.__rl.clipboard = 0; }")

    signals, errors = set(), []
    if el.evaluate(BLOCKED_BY_VALIDATION_JS):
        signals.add("validation")
    on_request = lambda _r: signals.add("network")
    on_console = lambda m: m.type == "error" and errors.append(m.text)
    on_pageerror = lambda e: errors.append(str(e))
    on_dialog = lambda d: (signals.add("dialog"), d.dismiss())
    on_download = lambda _d: signals.add("download")
    popups = []
    on_popup = lambda p: popups.append(p)
    handlers = [("request", on_request), ("console", on_console), ("pageerror", on_pageerror),
                ("dialog", on_dialog), ("download", on_download)]
    for ev, fn in handlers:
        page.on(ev, fn)
    ctx.on("page", on_popup)
    try:
        try:
            el.click(timeout=2000, no_wait_after=True)
        except PWError as exc:
            return {"signals": signals, "errors": errors, "obstructed": str(exc).splitlines()[0]}
        try:
            page.wait_for_load_state("networkidle", timeout=window_ms)
        except PWError:
            pass
        page.wait_for_timeout(window_ms)

        url_changed = _strip_empty_hash(page.url) != before["url"]
        if url_changed:
            signals.add("url")
        try:
            if el.evaluate(STATE_JS) != before["state"]:
                signals.add("state")
        except PWError:
            pass  # element gone after navigation
        try:
            state = page.evaluate("""() => ({ history: history.length, scroll: [scrollX, scrollY],
                mutations: window.__rl.mutations, clipboard: window.__rl.clipboard,
                focusMoved: !!document.activeElement && document.activeElement !== document.body &&
                            document.activeElement !== window.__rlFocusBefore })""")
        except PWError:
            state = None  # page navigated mid-evaluate; the URL signal covers it
        if state:
            # href="#" pushes a history entry without changing the page; only count history if the URL moved
            # or the page pushed state for the same URL itself.
            if state["history"] != before["history"] and (url_changed or not page.url.endswith("#")):
                signals.add("history")
            if state["scroll"] != before["scroll"]:
                signals.add("scroll")
            if state["mutations"]:
                signals.add("dom")
            if state["clipboard"]:
                signals.add("clipboard")
            if state["focusMoved"]:
                signals.add("focus")
        if popups:
            signals.add("popup")
        if _changed_pixels(before["shot"], page.screenshot()) > PIXEL_MIN:
            signals.add("screenshot")
    finally:
        for ev, fn in handlers:
            page.remove_listener(ev, fn)
        ctx.remove_listener("page", on_popup)
        for p in popups:
            p.close()
    return {"signals": signals, "errors": errors}


def probe_page(ctx: BrowserContext, url: str, *, window_ms: int = WINDOW_MS, role: str = "",
               task_id: str = "", run_id: str = "") -> tuple[list[dict], list[dict]]:
    """Probe every candidate control on `url`. Returns (per-control results, findings).

    `ctx` must already be logged in for `role` (e.g. created with a storage_state file).
    """
    ctx.add_init_script(INIT_JS)
    page = ctx.new_page()
    origin = urlparse(url).netloc
    _load(page, url)
    text_start = _lines(page)
    noisy = page_noise(page, window_ms)
    # Text lines that change with no click (clocks, counters) are ignored by the reload check.
    noisy_lines = {k for k, (a, b) in enumerate(zip(text_start, _lines(page))) if a != b}
    count = page.evaluate("() => window.__rlCandidates().length")
    results, findings = [], []

    for i in range(count):
        _load(page, url)
        info = page.evaluate("i => { const e = window.__rlCandidates()[i]; return e ? window.__rlDescribe(e) : null; }", i)
        if info is None:  # page rendered fewer controls on this reload
            continue
        href = info.get("href") or ""
        # Also match the link or form target: an icon-only "Log out" button has no text to match.
        if DESTRUCTIVE.search(" ".join(filter(None, (info["text"], href, info.get("action"))))):
            results.append({**info, "index": i, "verdict": "skipped_destructive", "signals": []})
            continue
        if href.startswith("http") and urlparse(href).netloc != origin:
            results.append({**info, "index": i, "verdict": "skipped_external", "signals": []})
            continue

        text_before = _stable(_lines(page), noisy_lines)
        first = _attempt(page, ctx, i, window_ms)
        attempts, errors = [first], list(first["errors"])
        signals = first["signals"] - noisy
        if not first.get("obstructed") and not errors and not signals:
            # Silent so far: reload to catch persisted state, then try once more.
            _load(page, url)
            if _stable(_lines(page), noisy_lines) != text_before:
                signals.add("persisted")
            second = _attempt(page, ctx, i, window_ms)
            attempts.append(second)
            errors += second["errors"]
            signals |= second["signals"] - noisy

        if errors:
            verdict = "broken"
        elif first.get("obstructed"):
            verdict = "obstructed"
        elif signals & VISIBLE_SIGNALS:
            verdict = "working"
        elif signals:
            verdict = "missing_feedback"
        else:
            verdict = "candidate_dead"
        result = {**info, "index": i, "verdict": verdict, "signals": sorted(signals), "errors": errors[:3],
                  "attempts": len(attempts), "ignored_noisy_signals": sorted(noisy)}
        results.append(result)

        evidence = {"text": info["text"], "signals": result["signals"], "attempts": len(attempts),
                    "window_ms": window_ms}
        common = dict(source="detector", url=url, element=info["selector"], role=role, task_id=task_id,
                      run_id=run_id)
        if verdict == "broken":
            findings.append(finding(category="functional", severity=3, issue_type="broken_control",
                                    evidence={**evidence, "errors": errors[:3]}, **common))
        elif verdict == "candidate_dead":
            findings.append(finding(category="functional", severity=3, issue_type="dead_control",
                                    evidence={**evidence, "needs_review": True}, **common))
        elif verdict == "obstructed":
            findings.append(finding(category="functional", severity=2, issue_type="obstructed_control",
                                    evidence={**evidence, "error": first["obstructed"]}, **common))
        elif verdict == "missing_feedback":
            findings.append(finding(category="usability", severity=1, issue_type="missing_feedback",
                                    evidence=evidence, **common))
    page.close()
    return results, findings
