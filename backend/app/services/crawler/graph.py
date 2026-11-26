from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union


@dataclass
class PageNode:
    node_id: str
    url: str
    role: str
    depth: int
    title: str
    dom_path: Optional[str] = None
    screenshot_path: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "url": self.url,
            "role": self.role,
            "depth": self.depth,
            "title": self.title,
            "dom_path": self.dom_path,
            "screenshot_path": self.screenshot_path,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PageNode":
        return cls(
            node_id=data["node_id"],
            url=data["url"],
            role=data["role"],
            depth=data["depth"],
            title=data.get("title", ""),
            dom_path=data.get("dom_path"),
            screenshot_path=data.get("screenshot_path"),
        )


@dataclass
class ActionEdge:
    source_id: str
    target_id: str
    action_type: str
    selector: str
    label: str = ""

    def to_dict(self) -> dict:
        return {
            "source_id": self.source_id,
            "target_id": self.target_id,
            "action_type": self.action_type,
            "selector": self.selector,
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ActionEdge":
        return cls(
            source_id=data["source_id"],
            target_id=data["target_id"],
            action_type=data.get("action_type", "click"),
            selector=data.get("selector", ""),
            label=data.get("label", ""),
        )


class NavigationGraph:
    def __init__(self) -> None:
        self._nodes: Dict[str, PageNode] = {}
        self._edges: List[ActionEdge] = []
        self._adj: Dict[str, List[str]] = {}

    def add_node(self, node: PageNode) -> None:
        self._nodes[node.node_id] = node
        self._adj.setdefault(node.node_id, [])

    def add_edge(self, edge: ActionEdge) -> None:
        self._edges.append(edge)
        self._adj.setdefault(edge.source_id, [])
        self._adj.setdefault(edge.target_id, [])
        self._adj[edge.source_id].append(edge.target_id)

    def get_node(self, node_id: str) -> Optional[PageNode]:
        return self._nodes.get(node_id)

    @property
    def nodes(self) -> List[PageNode]:
        return list(self._nodes.values())

    @property
    def edges(self) -> List[ActionEdge]:
        return list(self._edges)

    def __len__(self) -> int:
        return len(self._nodes)

    def neighbors(self, node_id: str) -> List[str]:
        seen = set()
        result: List[str] = []
        for target in self._adj.get(node_id, []):
            if target not in seen:
                seen.add(target)
                result.append(target)
        return result

    def bfs(self, start_id: str) -> List[str]:
        if start_id not in self._nodes:
            return []
        visited = {start_id}
        order = [start_id]
        queue = deque([start_id])
        while queue:
            current = queue.popleft()
            for nxt in self.neighbors(current):
                if nxt not in visited:
                    visited.add(nxt)
                    order.append(nxt)
                    queue.append(nxt)
        return order

    def shortest_path(self, start_id: str, goal_id: str) -> Optional[List[str]]:
        if start_id not in self._nodes or goal_id not in self._nodes:
            return None
        if start_id == goal_id:
            return [start_id]
        parents: Dict[str, Optional[str]] = {start_id: None}
        queue = deque([start_id])
        while queue:
            current = queue.popleft()
            for nxt in self.neighbors(current):
                if nxt in parents:
                    continue
                parents[nxt] = current
                if nxt == goal_id:
                    return self._reconstruct(parents, goal_id)
                queue.append(nxt)
        return None

    def all_shortest_paths(self, start_id: str, goal_id: str) -> List[List[str]]:
        if start_id not in self._nodes or goal_id not in self._nodes:
            return []
        if start_id == goal_id:
            return [[start_id]]
        dist: Dict[str, int] = {start_id: 0}
        queue = deque([start_id])
        while queue:
            current = queue.popleft()
            for nxt in self.neighbors(current):
                if nxt not in dist:
                    dist[nxt] = dist[current] + 1
                    queue.append(nxt)
        if goal_id not in dist:
            return []
        goal_dist = dist[goal_id]
        results: List[List[str]] = []
        stack: List[Tuple[str, List[str]]] = [(start_id, [start_id])]
        while stack:
            current, path = stack.pop()
            if current == goal_id:
                results.append(path)
                continue
            for nxt in self.neighbors(current):
                if dist.get(nxt) == dist[current] + 1 and dist[nxt] <= goal_dist:
                    stack.append((nxt, path + [nxt]))
        results.sort(key=lambda p: tuple(p))
        return results

    def paths_to_urls(
        self,
        start_ids: Union[str, Sequence[str]],
        goal_urls: Union[str, Sequence[str]],
        match: str = "exact",
    ) -> List[List[str]]:
        if match not in ("exact", "prefix"):
            raise ValueError("match must be 'exact' or 'prefix'")
        starts = [start_ids] if isinstance(start_ids, str) else list(start_ids)
        goals = [goal_urls] if isinstance(goal_urls, str) else list(goal_urls)
        goal_node_ids: List[str] = []
        for node in self._nodes.values():
            for goal in goals:
                if match == "exact" and node.url == goal:
                    goal_node_ids.append(node.node_id)
                    break
                if match == "prefix" and node.url.startswith(goal):
                    goal_node_ids.append(node.node_id)
                    break
        results: List[List[str]] = []
        seen = set()
        for start in starts:
            for goal_node_id in goal_node_ids:
                for path in self.all_shortest_paths(start, goal_node_id):
                    key = tuple(path)
                    if key not in seen:
                        seen.add(key)
                        results.append(path)
        results.sort(key=lambda p: (len(p), tuple(p)))
        return results

    def to_dict(self) -> dict:
        nodes = [n.to_dict() for n in sorted(self._nodes.values(), key=lambda n: n.node_id)]
        edges = [
            e.to_dict()
            for e in sorted(
                self._edges,
                key=lambda e: (e.source_id, e.target_id, e.action_type, e.selector, e.label),
            )
        ]
        return {"nodes": nodes, "edges": edges}

    @classmethod
    def from_dict(cls, data: dict) -> "NavigationGraph":
        graph = cls()
        for node_data in data.get("nodes", []):
            graph.add_node(PageNode.from_dict(node_data))
        for edge_data in data.get("edges", []):
            graph.add_edge(ActionEdge.from_dict(edge_data))
        return graph

    @staticmethod
    def _reconstruct(parents: Dict[str, Optional[str]], goal_id: str) -> List[str]:
        path: List[str] = []
        current: Optional[str] = goal_id
        while current is not None:
            path.append(current)
            current = parents[current]
        path.reverse()
        return path
