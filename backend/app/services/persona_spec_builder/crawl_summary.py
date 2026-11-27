"""Deterministic crawl-to-summary conversion for persona spec drafting (T5)."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .schemas import CrawlSummary


def _field(item: Any, name: str, default: str = "") -> str:
    if isinstance(item, dict):
        value = item.get(name, default)
    else:
        value = getattr(item, name, default)
    return value if isinstance(value, str) else ("" if value is None else str(value))


def _clean_list(values: list[str], limit: int | None = None) -> list[str]:
    cleaned = sorted({value.strip() for value in values if isinstance(value, str) and value.strip()})
    if limit is None:
        return cleaned
    return cleaned[: max(0, limit)]


def _url_path(url: str) -> str | None:
    path = urlparse(url).path
    if not path:
        return None
    return path if path.startswith("/") else f"/{path}"


def summarize_crawl(
    graph: Any,
    role: str,
    task_descriptions: list[str] | None = None,
    max_pages: int = 12,
    max_labels: int = 30,
) -> CrawlSummary:
    if isinstance(graph, dict):
        nodes = graph.get("nodes") or []
        edges = graph.get("edges") or []
        dashboard = graph.get("dashboard")
    else:
        nodes = getattr(graph, "nodes", []) or []
        edges = getattr(graph, "edges", []) or []
        dashboard = getattr(graph, "dashboard", None)
    nodes = list(nodes)
    edges = list(edges)
    titles = [_field(node, "title") for node in nodes]
    paths = []
    for node in nodes:
        path = _url_path(_field(node, "url"))
        if path is not None:
            paths.append(path)
    labels = [_field(edge, "label") for edge in edges]
    start_url = _field(nodes[0], "url") if nodes else ""
    summary = CrawlSummary(
        dashboard=str(dashboard) if dashboard else role,
        role=role,
        start_url=start_url or f"/{role}",
        page_titles=_clean_list(titles, max_pages),
        page_paths=_clean_list(paths, max_pages),
        notable_labels=_clean_list(labels, max_labels),
        task_descriptions=_clean_list(list(task_descriptions or [])),
    )
    return summary
