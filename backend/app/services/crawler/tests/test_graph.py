import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from crawler.graph import NavigationGraph, PageNode, ActionEdge


def _node(node_id, url=None, role="patient", depth=0, title=""):
    return PageNode(
        node_id=node_id,
        url=url if url is not None else f"http://localhost:3001/{node_id}",
        role=role,
        depth=depth,
        title=title,
    )


def _edge(source_id, target_id, action_type="click", selector="a", label=""):
    return ActionEdge(
        source_id=source_id,
        target_id=target_id,
        action_type=action_type,
        selector=selector,
        label=label,
    )


def _chain_graph():
    graph = NavigationGraph()
    for depth, node_id in enumerate(["a", "b", "c", "d"]):
        graph.add_node(_node(node_id, depth=depth))
    graph.add_edge(_edge("a", "b"))
    graph.add_edge(_edge("b", "c"))
    graph.add_edge(_edge("c", "d"))
    return graph


def test_bfs_order():
    graph = _chain_graph()
    assert graph.bfs("a") == ["a", "b", "c", "d"]


def test_bfs_unknown_start():
    graph = _chain_graph()
    assert graph.bfs("missing") == []


def test_shortest_path_success():
    graph = _chain_graph()
    assert graph.shortest_path("a", "d") == ["a", "b", "c", "d"]


def test_shortest_path_same_node():
    graph = _chain_graph()
    assert graph.shortest_path("b", "b") == ["b"]


def test_shortest_path_unreachable():
    graph = _chain_graph()
    graph.add_node(_node("z"))
    assert graph.shortest_path("a", "z") is None


def test_shortest_path_unknown_node():
    graph = _chain_graph()
    assert graph.shortest_path("a", "missing") is None


def test_all_shortest_paths_diamond():
    graph = NavigationGraph()
    for node_id in ["a", "b", "c", "d"]:
        graph.add_node(_node(node_id))
    graph.add_edge(_edge("a", "b"))
    graph.add_edge(_edge("a", "c"))
    graph.add_edge(_edge("b", "d"))
    graph.add_edge(_edge("c", "d"))
    assert graph.all_shortest_paths("a", "d") == [
        ["a", "b", "d"],
        ["a", "c", "d"],
    ]


def test_all_shortest_paths_ignores_longer_routes():
    graph = NavigationGraph()
    for node_id in ["a", "b", "c", "d"]:
        graph.add_node(_node(node_id))
    graph.add_edge(_edge("a", "b"))
    graph.add_edge(_edge("b", "d"))
    graph.add_edge(_edge("a", "c"))
    graph.add_edge(_edge("c", "b"))
    assert graph.all_shortest_paths("a", "d") == [["a", "b", "d"]]


def test_all_shortest_paths_unreachable():
    graph = _chain_graph()
    graph.add_node(_node("z"))
    assert graph.all_shortest_paths("a", "z") == []


def test_paths_to_urls_exact():
    graph = NavigationGraph()
    graph.add_node(_node("home", "http://localhost:3001/"))
    graph.add_node(_node("records", "http://localhost:3001/patient/records"))
    graph.add_node(_node("records_query", "http://localhost:3001/patient/records?x=1"))
    graph.add_edge(_edge("home", "records"))
    assert graph.paths_to_urls(
        ["home"], ["http://localhost:3001/patient/records"], match="exact"
    ) == [["home", "records"]]


def test_paths_to_urls_prefix():
    graph = NavigationGraph()
    graph.add_node(_node("home", "http://localhost:3001/"))
    graph.add_node(_node("records", "http://localhost:3001/patient/records"))
    graph.add_node(_node("records_query", "http://localhost:3001/patient/records?x=1"))
    graph.add_edge(_edge("home", "records"))
    graph.add_edge(_edge("home", "records_query"))
    assert graph.paths_to_urls(
        ["home"], ["http://localhost:3001/patient/records"], match="prefix"
    ) == [["home", "records"], ["home", "records_query"]]


def test_paths_to_urls_invalid_match():
    graph = NavigationGraph()
    graph.add_node(_node("home"))
    try:
        graph.paths_to_urls(["home"], ["x"], match="regex")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_to_dict_from_dict_round_trip():
    graph = _chain_graph()
    data = graph.to_dict()
    restored = NavigationGraph.from_dict(data)
    assert restored.to_dict() == data
    assert restored.bfs("a") == ["a", "b", "c", "d"]
    assert restored.get_node("c").url == "http://localhost:3001/c"


def test_to_dict_deterministic():
    first = _chain_graph()

    second = NavigationGraph()
    depths = {"a": 0, "b": 1, "c": 2, "d": 3}
    for node_id in ["d", "c", "b", "a"]:
        second.add_node(_node(node_id, depth=depths[node_id]))
    for source_id, target_id in [("c", "d"), ("a", "b"), ("b", "c")]:
        second.add_edge(_edge(source_id, target_id))

    assert first.to_dict() == second.to_dict()


def test_crawler_imports_without_playwright():
    import crawler.crawler as crawler_module

    assert hasattr(crawler_module, "crawl")
    assert hasattr(crawler_module, "CrawlConfig")
    assert hasattr(crawler_module, "find_outcome_paths")
