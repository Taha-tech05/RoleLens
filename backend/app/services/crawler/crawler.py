from __future__ import annotations

import hashlib
import json
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Set, Tuple
from urllib.parse import urljoin, urlsplit, urlunsplit

from .graph import ActionEdge, NavigationGraph, PageNode
from .login import LoginError, login_with_retry

CLICKABLE_SELECTOR = 'a, button, [role="button"], input[type="submit"]'

_SELECTOR_JS = """
el => {
    if (el.id) return '#' + CSS.escape(el.id);
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 6) {
        let part = node.tagName.toLowerCase();
        if (node.id) {
            parts.unshift('#' + CSS.escape(node.id));
            break;
        }
        const parent = node.parentElement;
        if (parent) {
            const siblings = Array.from(parent.children).filter(c => c.tagName === node.tagName);
            if (siblings.length > 1) {
                part += ':nth-of-type(' + (siblings.indexOf(node) + 1) + ')';
            }
        }
        parts.unshift(part);
        node = node.parentElement;
    }
    return parts.join(' > ');
}
"""

# Controls that end the session. They are not clicked until every other page has been crawled.
_LOGOUT_RE = re.compile(r"\b(?:log|sign)[\s_-]*(?:out|off)\b", re.I)

_EMAIL_SELECTORS = (
    'input[type="email"]',
    'input[name="email"]',
    'input[id="email"]',
    'input[name="username"]',
    'input[type="text"]',
)

_PASSWORD_SELECTORS = (
    'input[type="password"]',
    'input[name="password"]',
    'input[id="password"]',
)

_SUBMIT_SELECTORS = (
    'button[type="submit"]',
    'input[type="submit"]',
    'button:has-text("Sign in")',
    'button:has-text("Log in")',
    'button:has-text("Login")',
)


@dataclass
class CrawlConfig:
    base_url: str
    role: str
    login_email: str
    login_password: str
    output_dir: str
    start_path: str = "/login"
    max_pages: int = 25
    max_depth: int = 3
    headless: bool = True


def _normalize_url(url: str, base_url: str) -> str:
    joined = urljoin(base_url, url)
    parts = urlsplit(joined)
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, parts.query, ""))


def _is_internal(url: str, base_url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return False
    base = urlsplit(base_url)
    return parts.netloc.lower() == base.netloc.lower()


def _node_id(role: str, url: str) -> str:
    safe_role = re.sub(r"[^A-Za-z0-9_-]+", "-", role).strip("-") or "role"
    digest = hashlib.sha1(f"{role}|{url}".encode("utf-8")).hexdigest()[:12]
    return f"{safe_role}-{digest}"


def _make_node(role: str, url: str, depth: int) -> PageNode:
    return PageNode(node_id=_node_id(role, url), url=url, role=role, depth=depth, title="")


def _safe_title(page) -> str:
    try:
        return page.title()
    except Exception:
        return ""


def _save_artifacts(page, output_dir: Path, node_id: str) -> Tuple[Optional[str], Optional[str]]:
    nodes_dir = output_dir / "nodes"
    nodes_dir.mkdir(parents=True, exist_ok=True)
    dom_path = nodes_dir / f"{node_id}.html"
    try:
        dom_path.write_text(page.content(), encoding="utf-8")
        dom_value: Optional[str] = str(dom_path)
    except Exception:
        dom_value = None
    screenshot_path = nodes_dir / f"{node_id}.png"
    try:
        page.screenshot(path=str(screenshot_path), full_page=True)
        shot_value: Optional[str] = str(screenshot_path)
    except Exception:
        shot_value = None
    return dom_value, shot_value


def _fill_first(page, selectors: Sequence[str], value: str) -> bool:
    for selector in selectors:
        locator = page.locator(selector)
        try:
            if locator.count() > 0:
                locator.first.fill(value)
                return True
        except Exception:
            continue
    return False


def _wait_settle(page, timeout: int = 3000) -> None:
    try:
        page.wait_for_load_state("networkidle", timeout=timeout)
    except Exception:
        return


def _submit_login_form(page, config: CrawlConfig) -> None:
    if not _fill_first(page, _EMAIL_SELECTORS, config.login_email):
        raise LoginError("login failed: no email or username field found")
    if not _fill_first(page, _PASSWORD_SELECTORS, config.login_password):
        raise LoginError("login failed: no password field found")
    for selector in _SUBMIT_SELECTORS:
        locator = page.locator(selector)
        try:
            if locator.count() > 0:
                locator.first.click()
                return
        except Exception:
            continue
    page.locator('input[type="password"]').first.press("Enter")


def _login(page, config: CrawlConfig) -> str:
    login_url = _normalize_url(config.start_path, config.base_url)
    login_with_retry(page, login_url, lambda: _submit_login_form(page, config))
    return login_url


def _shows_password_field(page) -> bool:
    try:
        return page.locator('input[type="password"]:visible').count() > 0
    except Exception:
        return False


def _open_logged_in(page, url: str, config: CrawlConfig) -> bool:
    """Open ``url``; if the session was lost (redirected to the login form), log in again and retry once."""
    login_path = urlsplit(_normalize_url(config.start_path, config.base_url)).path
    for attempt in range(2):
        try:
            page.goto(url, wait_until="domcontentloaded")
            _wait_settle(page)
        except Exception:
            return False
        lost = (
            urlsplit(url).path != login_path
            and urlsplit(page.url).path == login_path
            and _shows_password_field(page)
        )
        if not lost:
            return True
        if attempt == 0:
            try:
                _login(page, config)
            except LoginError:  # keep the graph crawled so far instead of losing the whole crawl
                return False
    return False


def _is_logout(label: str, href: Optional[str], locator) -> bool:
    values = [label, href or ""]
    for attribute in ("aria-label", "title"):
        try:
            values.append(locator.get_attribute(attribute) or "")
        except Exception:
            continue
    return any(_LOGOUT_RE.search(value) for value in values)


def _label_for(locator) -> str:
    try:
        text = (locator.inner_text(timeout=1000) or "").strip()
    except Exception:
        text = ""
    if text:
        return text
    for attribute in ("aria-label", "value", "title", "alt"):
        try:
            value = locator.get_attribute(attribute)
        except Exception:
            value = None
        if value:
            return value.strip()
    return ""


def _selector_for(locator) -> str:
    try:
        selector = locator.evaluate(_SELECTOR_JS)
        if selector:
            return selector
    except Exception:
        pass
    return CLICKABLE_SELECTOR


def _href_for(locator) -> Optional[str]:
    try:
        return locator.get_attribute("href")
    except Exception:
        return None


def _is_submit(locator) -> bool:
    try:
        tag = locator.evaluate("el => el.tagName.toLowerCase()")
        input_type = (locator.get_attribute("type") or "").lower()
        if tag == "input" and input_type == "submit":
            return True
        if tag == "button" and input_type == "submit":
            return True
    except Exception:
        return False
    return False


def _click_target(page, locator, current_url: str, config: CrawlConfig) -> Optional[str]:
    resulting: Optional[str] = None
    try:
        locator.click(timeout=3000)
        _wait_settle(page)
        resulting = _normalize_url(page.url, config.base_url)
    except Exception:
        resulting = None
    finally:
        try:
            if _normalize_url(page.url, config.base_url) != current_url:
                page.goto(current_url, wait_until="domcontentloaded")
                _wait_settle(page)
        except Exception:
            pass
    if resulting is None or resulting == current_url:
        return None
    return resulting


def _ensure_node(
    graph: NavigationGraph,
    role: str,
    url: str,
    depth: int,
    seen: Set[Tuple[str, str]],
    max_pages: int,
) -> Optional[PageNode]:
    key = (url, role)
    if key in seen:
        for node in graph.nodes:
            if node.url == url and node.role == role:
                return node
        return None
    if len(graph) >= max_pages:
        return None
    node = _make_node(role, url, depth)
    graph.add_node(node)
    seen.add(key)
    return node


def _expand(
    page,
    config: CrawlConfig,
    graph: NavigationGraph,
    node_id: str,
    current_url: str,
    depth: int,
    queue: deque,
    queued: Set[str],
    captured: Set[str],
    seen: Set[Tuple[str, str]],
    logouts: List[Tuple[str, str, str, str]],
) -> None:
    locators = page.locator(CLICKABLE_SELECTOR)
    try:
        count = locators.count()
    except Exception:
        return
    for index in range(count):
        if len(graph) >= config.max_pages:
            break
        locator = locators.nth(index)
        try:
            if not locator.is_visible():
                continue
        except Exception:
            continue
        selector = _selector_for(locator)
        label = _label_for(locator)
        action_type = "click"
        target_url: Optional[str] = None
        href = _href_for(locator)
        if _is_logout(label, href, locator):
            logouts.append((node_id, current_url, selector, label))
            continue
        if href:
            resolved = _normalize_url(href, current_url)
            if _is_internal(resolved, config.base_url):
                target_url = resolved
                action_type = "navigate"
        if target_url is None:
            target_url = _click_target(page, locator, current_url, config)
            if target_url is None:
                continue
            action_type = "submit" if _is_submit(locator) else "click"
        target_url = _normalize_url(target_url, current_url)
        if not _is_internal(target_url, config.base_url):
            continue
        if target_url == current_url:
            continue
        target_node = _ensure_node(graph, config.role, target_url, depth + 1, seen, config.max_pages)
        if target_node is None:
            continue
        graph.add_edge(
            ActionEdge(
                source_id=node_id,
                target_id=target_node.node_id,
                action_type=action_type,
                selector=selector,
                label=label,
            )
        )
        if target_node.node_id not in captured and target_node.node_id not in queued:
            queued.add(target_node.node_id)
            queue.append((target_url, depth + 1, target_node.node_id))


def _record_logouts(
    page,
    config: CrawlConfig,
    graph: NavigationGraph,
    logouts: List[Tuple[str, str, str, str]],
    seen: Set[Tuple[str, str]],
    output_dir: Path,
) -> None:
    """Run last, once every other page is captured: click each distinct sign-out control once and add an edge
    from every page that shows it. The signed-out page is captured but not expanded."""
    destinations: dict = {}
    for source_id, source_url, selector, label in logouts:
        if label not in destinations:
            if not _open_logged_in(page, source_url, config):
                continue
            try:
                page.locator(selector).first.click(timeout=3000)
                # Sign-out is often a request followed by a client-side redirect, so wait for the URL to move.
                page.wait_for_url(lambda url: _normalize_url(url, config.base_url) != source_url, timeout=10_000)
                _wait_settle(page)
            except Exception:
                continue
            target_url = _normalize_url(page.url, config.base_url)
            if not _is_internal(target_url, config.base_url):
                continue
            is_new = (target_url, config.role) not in seen
            source = graph.get_node(source_id)
            depth = (source.depth if source else 0) + 1
            target = _ensure_node(graph, config.role, target_url, depth, seen, config.max_pages)
            if target is None:
                continue
            if is_new:
                target.title = _safe_title(page)
                target.dom_path, target.screenshot_path = _save_artifacts(page, output_dir, target.node_id)
            destinations[label] = target.node_id
        graph.add_edge(
            ActionEdge(
                source_id=source_id,
                target_id=destinations[label],
                action_type="click",
                selector=selector,
                label=label,
            )
        )


def crawl(config: CrawlConfig) -> NavigationGraph:
    from playwright.sync_api import sync_playwright

    output_dir = Path(config.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "nodes").mkdir(parents=True, exist_ok=True)

    graph = NavigationGraph()
    seen: Set[Tuple[str, str]] = set()
    captured: Set[str] = set()
    queued: Set[str] = set()
    logouts: List[Tuple[str, str, str, str]] = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=config.headless)
        context = browser.new_context()
        page = context.new_page()
        try:
            login_url = _login(page, config)
            start_url = _normalize_url(page.url or login_url, config.base_url)
            start_node = _make_node(config.role, start_url, 0)
            graph.add_node(start_node)
            seen.add((start_url, config.role))
            queued.add(start_node.node_id)
            queue: deque = deque([(start_url, 0, start_node.node_id)])

            while queue and len(captured) < config.max_pages:
                url, depth, node_id = queue.popleft()
                if node_id in captured:
                    continue
                if not _open_logged_in(page, url, config):
                    continue
                node = graph.get_node(node_id)
                if node is not None:
                    node.title = _safe_title(page)
                    node.dom_path, node.screenshot_path = _save_artifacts(page, output_dir, node_id)
                captured.add(node_id)
                if depth >= config.max_depth:
                    continue
                _expand(
                    page,
                    config,
                    graph,
                    node_id,
                    url,
                    depth,
                    queue,
                    queued,
                    captured,
                    seen,
                    logouts,
                )
            _record_logouts(page, config, graph, logouts, seen, output_dir)
        finally:
            context.close()
            browser.close()

    graph_path = output_dir / "graph.json"
    graph_path.write_text(json.dumps(graph.to_dict(), indent=2), encoding="utf-8")
    return graph


def find_outcome_paths(
    graph: NavigationGraph,
    outcome_urls: Sequence[str],
    start_id: str,
    match: str = "prefix",
) -> List[List[str]]:
    if isinstance(outcome_urls, str):
        outcome_urls = [outcome_urls]
    return graph.paths_to_urls([start_id], list(outcome_urls), match=match)
