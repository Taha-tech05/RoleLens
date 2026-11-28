"""Convert the crawler navigation graph into the statistics analyzer's format.

The crawler emits ``{"nodes": [...], "edges": [ActionEdge...]}`` while
``app.services.evaluation.metrics.NavigationGraph`` expects
``{"edges": [{"from": node, "to": node}],
"tasks": {task_id: {"start": node, "targets": [node, ...]}}}``.

Node IDs are opaque (derived from role + URL), so task references may be either
node IDs or URLs. URLs are resolved against the crawled nodes deterministically:
exact node ID, exact URL, exact path, then path prefix.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from .graph import NavigationGraph

NodeRef = Union[str, None]


def _normalize_path(value: str) -> str:
    """Return the URL path without a trailing slash (except for the root)."""
    from urllib.parse import urlsplit

    path = urlsplit(str(value)).path or "/"
    if path != "/":
        path = path.rstrip("/") or "/"
    return path


def _sorted_nodes(graph: NavigationGraph):
    return sorted(graph.nodes, key=lambda node: node.node_id)


def resolve_node_id(graph: NavigationGraph, ref: NodeRef) -> Optional[str]:
    """Resolve a node ID or URL/path reference to a node ID in ``graph``.

    Resolution order is deterministic: an existing node ID is returned
    unchanged, then an exact URL match, then an exact path match, then a path
    prefix match (shortest path first, ties broken by node ID). Returns
    ``None`` when nothing matches.
    """
    if ref is None:
        return None

    ref = str(ref)
    nodes = _sorted_nodes(graph)

    if any(node.node_id == ref for node in nodes):
        return ref

    for node in nodes:
        if node.url == ref:
            return node.node_id

    ref_path = _normalize_path(ref)
    for node in nodes:
        if _normalize_path(node.url) == ref_path:
            return node.node_id

    prefix = "/" if ref_path == "/" else ref_path + "/"
    candidates: List[tuple] = []
    for node in nodes:
        node_path = _normalize_path(node.url)
        if node_path == ref_path or node_path.startswith(prefix):
            candidates.append((len(node_path), node.node_id))
    if candidates:
        candidates.sort()
        return candidates[0][1]
    return None


def to_analysis_dict(
    graph: NavigationGraph,
    tasks: Optional[Mapping[str, Mapping[str, Any]]] = None,
) -> dict:
    """Build analyzer-format JSON from a crawler graph and a task mapping.

    ``tasks`` maps ``task_id`` to ``{"start": <url-or-node-id>,
    "targets": [<url-or-node-id>, ...]}``. Unresolved references are dropped
    from ``tasks`` and reported under ``unresolved`` instead of raising.
    """
    tasks = tasks or {}

    edge_keys = sorted({(edge.source_id, edge.target_id) for edge in graph.edges})
    result: Dict[str, Any] = {
        "edges": [{"from": source_id, "to": target_id} for source_id, target_id in edge_keys],
        "tasks": {},
    }

    unresolved: Dict[str, Dict[str, Any]] = {}
    for task_id in sorted(tasks):
        spec = tasks[task_id] or {}
        start_ref = spec.get("start")
        target_refs: Sequence[Any] = spec.get("targets") or []

        start_id = resolve_node_id(graph, start_ref)
        missing: Dict[str, Any] = {}
        if start_id is None:
            missing["start"] = start_ref

        resolved_targets = []
        seen_targets = set()
        missing_targets = []
        for target_ref in target_refs:
            target_id = resolve_node_id(graph, target_ref)
            if target_id is None:
                missing_targets.append(target_ref)
            elif target_id not in seen_targets:
                seen_targets.add(target_id)
                resolved_targets.append(target_id)
        if missing_targets:
            missing["targets"] = missing_targets
        if missing:
            unresolved[task_id] = missing

        if start_id is None:
            continue
        result["tasks"][task_id] = {
            "start": start_id,
            "targets": sorted(resolved_targets),
        }

    if unresolved:
        result["unresolved"] = unresolved
    return result


def load_task_list(path: Union[str, Path]) -> List[dict]:
    """Load a task list JSON file (a list or an object with a ``tasks`` list)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("tasks", [])
    return list(data)


def tasks_from_task_list(
    task_list: Sequence[Mapping[str, Any]],
    *,
    start_url: Optional[str] = None,
    start_urls: Optional[Mapping[str, str]] = None,
) -> Dict[str, dict]:
    """Build the analyzer ``tasks`` mapping from a task list.

    Only tasks whose ``expected_outcome.type`` is ``"url"`` are included. The
    start page is the role's default landing page (``/<role>``), overridable
    per role via ``start_urls`` or globally via ``start_url``.
    """
    start_urls = start_urls or {}
    tasks: Dict[str, dict] = {}
    for task in task_list:
        outcome = task.get("expected_outcome") or {}
        if outcome.get("type") != "url":
            continue
        value = outcome.get("value")
        if not value:
            continue
        task_id = task.get("task_id")
        if not task_id:
            continue
        role = task.get("role") or ""
        start = start_urls.get(role) or start_url or (f"/{role}" if role else "/")
        tasks[task_id] = {"start": start, "targets": [value]}
    return tasks
