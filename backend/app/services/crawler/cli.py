from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from crawler.crawler import CrawlConfig, crawl, find_outcome_paths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Crawl a role-based dashboard with Playwright and build a navigation graph."
    )
    parser.add_argument("--base-url", required=True, help="Dashboard root, e.g. http://localhost:3001")
    parser.add_argument("--role", required=True, help="Role label, e.g. patient")
    parser.add_argument("--email", required=True, help="Login email")
    parser.add_argument("--password", required=True, help="Login password")
    parser.add_argument("--start-path", default="/login", help="Login path relative to base URL")
    parser.add_argument(
        "--outcome-url",
        action="append",
        default=[],
        help="Outcome URL (repeatable) to compute shortest paths to",
    )
    parser.add_argument("--max-pages", type=int, default=25)
    parser.add_argument("--max-depth", type=int, default=3)
    parser.add_argument("--output-dir", default="crawl_output")
    parser.add_argument("--no-headless", action="store_true", help="Show the browser window")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    config = CrawlConfig(
        base_url=args.base_url,
        role=args.role,
        login_email=args.email,
        login_password=args.password,
        output_dir=args.output_dir,
        start_path=args.start_path,
        max_pages=args.max_pages,
        max_depth=args.max_depth,
        headless=not args.no_headless,
    )
    graph = crawl(config)

    print(f"Nodes: {len(graph.nodes)}")
    for node in graph.nodes:
        print(f"  [{node.node_id}] {node.url} (depth={node.depth}, title={node.title!r})")

    print(f"Edges: {len(graph.edges)}")
    for edge in graph.edges:
        print(
            f"  {edge.source_id} -> {edge.target_id} "
            f"[{edge.action_type}] {edge.label!r} via {edge.selector}"
        )

    if args.outcome_url:
        starts = [node.node_id for node in graph.nodes if node.depth == 0]
        if not starts and graph.nodes:
            starts = [graph.nodes[0].node_id]
        for start_id in starts:
            paths = find_outcome_paths(graph, args.outcome_url, start_id)
            if paths:
                print(f"Shortest paths from {start_id} to outcomes:")
                for path in paths:
                    print("  " + " -> ".join(path))
            else:
                print(f"No path from {start_id} to outcomes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
