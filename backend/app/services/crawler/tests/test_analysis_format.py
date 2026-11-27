import json
import sys
from pathlib import Path

import pytest

_SERVICES = Path(__file__).resolve().parents[2]
_BACKEND = Path(__file__).resolve().parents[4]
for _path in (_BACKEND, _SERVICES):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from crawler.analysis_format import (  # noqa: E402
    load_task_list,
    resolve_node_id,
    tasks_from_task_list,
    to_analysis_dict,
)
from crawler.graph import ActionEdge, NavigationGraph, PageNode  # noqa: E402

BASE = "http://localhost:3001"


def _node(node_id, url, role="patient", depth=0, title=""):
    return PageNode(node_id=node_id, url=url, role=role, depth=depth, title=title)


def _edge(source_id, target_id, action_type="click", selector="a", label=""):
    return ActionEdge(
        source_id=source_id,
        target_id=target_id,
        action_type=action_type,
        selector=selector,
        label=label,
    )


def _graph():
    graph = NavigationGraph()
    graph.add_node(_node("home", f"{BASE}/patient", depth=0))
    graph.add_node(_node("records", f"{BASE}/patient/records", depth=1))
    graph.add_node(_node("book", f"{BASE}/patient/book", depth=1))
    graph.add_node(_node("record-detail", f"{BASE}/patient/records/123", depth=2))
    graph.add_edge(_edge("home", "records"))
    graph.add_edge(_edge("home", "book"))
    graph.add_edge(_edge("records", "record-detail"))
    return graph


def test_edges_converted_to_from_to():
    graph = _graph()
    result = to_analysis_dict(graph, {})
    assert result["edges"] == [
        {"from": "home", "to": "book"},
        {"from": "home", "to": "records"},
        {"from": "records", "to": "record-detail"},
    ]
    assert result["tasks"] == {}


def test_duplicate_edges_are_collapsed():
    graph = NavigationGraph()
    graph.add_node(_node("a", f"{BASE}/a"))
    graph.add_node(_node("b", f"{BASE}/b"))
    graph.add_edge(_edge("a", "b"))
    graph.add_edge(_edge("a", "b", action_type="navigate"))
    assert to_analysis_dict(graph, {})["edges"] == [{"from": "a", "to": "b"}]


def test_resolve_exact_url_and_node_id():
    graph = _graph()
    assert resolve_node_id(graph, f"{BASE}/patient/records") == "records"
    assert resolve_node_id(graph, "records") == "records"


def test_resolve_exact_path():
    graph = _graph()
    assert resolve_node_id(graph, "/patient/records") == "records"
    assert resolve_node_id(graph, "/patient/records/123") == "record-detail"


def test_resolve_path_prefix():
    graph = NavigationGraph()
    graph.add_node(_node("home", f"{BASE}/patient"))
    graph.add_node(_node("visit", f"{BASE}/patient/records/123/visit"))
    assert resolve_node_id(graph, "/patient/records/123") == "visit"


def test_resolve_prefix_is_deterministic():
    graph = NavigationGraph()
    graph.add_node(_node("z-records", f"{BASE}/patient/records"))
    graph.add_node(_node("a-book", f"{BASE}/patient/book"))
    # No exact "/patient" node: shortest matching path wins, ties by node ID.
    assert resolve_node_id(graph, "/patient") == "a-book"


def test_resolve_unknown_returns_none():
    graph = _graph()
    assert resolve_node_id(graph, "/does-not-exist") is None
    assert resolve_node_id(graph, None) is None


def test_tasks_resolved_and_unresolved_targets_reported():
    graph = _graph()
    tasks = {
        "DA-PAT-01": {"start": "/patient", "targets": ["/patient/records"]},
        "DA-PAT-05": {"start": f"{BASE}/patient", "targets": ["/login"]},
    }
    result = to_analysis_dict(graph, tasks)
    assert result["tasks"]["DA-PAT-01"] == {"start": "home", "targets": ["records"]}
    assert result["tasks"]["DA-PAT-05"] == {"start": "home", "targets": []}
    assert result["unresolved"] == {"DA-PAT-05": {"targets": ["/login"]}}


def test_unresolved_start_skips_task():
    graph = _graph()
    result = to_analysis_dict(
        graph, {"t": {"start": "/missing", "targets": ["/patient/records"]}}
    )
    assert "t" not in result["tasks"]
    assert result["unresolved"] == {"t": {"start": "/missing"}}


def test_targets_are_deduped_and_sorted():
    graph = _graph()
    result = to_analysis_dict(
        graph,
        {
            "t": {
                "start": "/patient",
                "targets": ["/patient/records", "records", f"{BASE}/patient/book"],
            }
        },
    )
    assert result["tasks"]["t"]["targets"] == ["book", "records"]


def test_task_keys_are_sorted():
    graph = _graph()
    tasks = {
        "b": {"start": "/patient", "targets": ["/patient/records"]},
        "a": {"start": "/patient", "targets": ["/patient/book"]},
    }
    result = to_analysis_dict(graph, tasks)
    assert list(result["tasks"]) == ["a", "b"]


def test_deterministic_regardless_of_insertion_order():
    first = _graph()

    second = NavigationGraph()
    second.add_node(_node("record-detail", f"{BASE}/patient/records/123", depth=2))
    second.add_node(_node("book", f"{BASE}/patient/book", depth=1))
    second.add_node(_node("records", f"{BASE}/patient/records", depth=1))
    second.add_node(_node("home", f"{BASE}/patient", depth=0))
    second.add_edge(_edge("records", "record-detail"))
    second.add_edge(_edge("home", "book"))
    second.add_edge(_edge("home", "records"))

    tasks = {"t": {"start": "/patient", "targets": ["/patient/records"]}}
    assert to_analysis_dict(first, tasks) == to_analysis_dict(second, tasks)


def test_load_and_build_tasks_from_task_list(tmp_path):
    task_file = tmp_path / "tasks.json"
    task_file.write_text(
        json.dumps(
            [
                {
                    "task_id": "DA-PAT-01",
                    "role": "patient",
                    "expected_outcome": {"type": "url", "value": "/patient/records"},
                },
                {
                    "task_id": "DA-PAT-02",
                    "role": "patient",
                    "expected_outcome": {"type": "text", "value": "pending"},
                },
                {
                    "task_id": "DA-DOC-01",
                    "role": "doctor",
                    "expected_outcome": {"type": "url", "value": "/doctor/patients"},
                },
            ]
        ),
        encoding="utf-8",
    )

    task_list = load_task_list(task_file)
    tasks = tasks_from_task_list(task_list)
    assert tasks == {
        "DA-PAT-01": {"start": "/patient", "targets": ["/patient/records"]},
        "DA-DOC-01": {"start": "/doctor", "targets": ["/doctor/patients"]},
    }

    overridden = tasks_from_task_list(task_list, start_url="/home")
    assert overridden["DA-PAT-01"]["start"] == "/home"
    assert overridden["DA-DOC-01"]["start"] == "/home"

    per_role = tasks_from_task_list(
        task_list, start_urls={"patient": f"{BASE}/patient"}
    )
    assert per_role["DA-PAT-01"]["start"] == f"{BASE}/patient"
    assert per_role["DA-DOC-01"]["start"] == "/doctor"


def test_compatible_with_evaluation_metrics_shortest_path():
    pytest.importorskip("pandas")
    from app.services.evaluation.metrics import NavigationGraph as MetricsGraph

    graph = _graph()
    analysis = to_analysis_dict(
        graph,
        {"DA-PAT-01": {"start": "/patient", "targets": ["/patient/records"]}},
    )
    metrics_graph = MetricsGraph(analysis)
    assert metrics_graph.shortest("DA-PAT-01") == (1, 1)

    unreachable = to_analysis_dict(
        graph,
        {"DA-PAT-05": {"start": "/patient", "targets": ["/login"]}},
    )
    assert MetricsGraph(unreachable).shortest("DA-PAT-05") == (None, 0)


def test_cli_analysis_flags_are_optional():
    from crawler.cli import build_parser

    args = build_parser().parse_args(
        ["--base-url", BASE, "--role", "patient", "--email", "a@b.c", "--password", "x"]
    )
    assert args.analysis_out is None
    assert args.tasks is None
    assert args.start_url is None
