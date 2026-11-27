from app.services.crawler.graph import ActionEdge, NavigationGraph, PageNode
from app.services.persona_spec_builder.crawl_summary import summarize_crawl


def test_summarize_crawl_from_dict_sorts_deduplicates_and_truncates():
    graph = {
        "nodes": [
            {"url": "https://clinic.example/b", "title": "Beta"},
            {"url": "https://clinic.example/a", "title": "Alpha"},
            {"url": "https://clinic.example/a", "title": "Alpha"},
            {"url": "https://clinic.example/c", "title": "Gamma"},
        ],
        "edges": [
            {"label": "Book"},
            {"label": "Cancel"},
            {"label": "Book"},
        ],
    }
    summary = summarize_crawl(
        graph,
        "receptionist",
        task_descriptions=["Follow-up", "Appointment", "Follow-up"],
        max_pages=2,
        max_labels=1,
    )

    assert summary.dashboard == "receptionist"
    assert summary.role == "receptionist"
    assert summary.start_url == "https://clinic.example/b"
    assert summary.page_titles == ["Alpha", "Beta"]
    assert summary.page_paths == ["/a", "/b"]
    assert summary.notable_labels == ["Book"]
    assert summary.task_descriptions == ["Appointment", "Follow-up"]


def test_summarize_crawl_from_navigation_graph():
    graph = NavigationGraph()
    graph.add_node(PageNode("n2", "https://clinic.example/second", "receptionist", 1, "Second"))
    graph.add_node(PageNode("n1", "/first", "receptionist", 0, "First"))
    graph.add_edge(ActionEdge("n1", "n2", "click", "#next", "Next"))

    summary = summarize_crawl(graph, "receptionist")

    assert summary.start_url == "https://clinic.example/second"
    assert summary.page_titles == ["First", "Second"]
    assert summary.page_paths == ["/first", "/second"]
    assert summary.notable_labels == ["Next"]
    assert summary.task_descriptions == []


def test_summarize_crawl_empty_graph_uses_role_fallback():
    summary = summarize_crawl({"nodes": [], "edges": []}, "patient")

    assert summary.start_url == "/patient"
    assert summary.page_titles == []
    assert summary.page_paths == []
    assert summary.notable_labels == []


def test_summarize_crawl_normalizes_relative_paths():
    summary = summarize_crawl({"nodes": [{"url": "records", "title": "Records"}], "edges": []}, "doctor")

    assert summary.page_paths == ["/records"]
