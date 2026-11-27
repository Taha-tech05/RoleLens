# Crawler and navigation graph

Playwright-based crawler for RoleLens dashboards. It logs in as a given role,
breadth-first walks clickable elements, and records every visited page as a
node plus every action as an edge. Per-node DOM and screenshots are saved to
disk, and all shortest paths to owner-defined outcome pages can be computed.

`graph.py` is pure standard-library code: no Playwright import, deterministic
serialization, and standalone BFS / shortest-path helpers.

## Install

```bash
pip install -r backend/app/services/crawler/requirements.txt
playwright install chromium
```

The graph module and its tests do not need Playwright installed. Only
`crawler.crawl()` imports `playwright` (lazily, inside the function).

## CLI example (Dashboard A, patient)

```bash
python backend/app/services/crawler/cli.py \
  --base-url http://localhost:3001 \
  --role patient \
  --email sara@example.com \
  --password patient123 \
  --start-path /login \
  --outcome-url /patient/records \
  --max-pages 25 \
  --max-depth 3 \
  --output-dir crawl_output/patient
```

The command prints all nodes and edges, then the shortest paths from the
logged-in start page to any page whose URL matches an `--outcome-url`
(prefix match by default).

## Artifacts

```
crawl_output/patient/
  graph.json          # {"nodes": [...], "edges": [...]} (deterministic order)
  nodes/
    <node_id>.html    # captured DOM (page.content())
    <node_id>.png     # full-page screenshot
```

Node IDs are derived from `role` and normalized URL, so repeated crawls of the
same pages produce stable IDs. URLs are normalized by resolving against the
base URL and dropping fragments; deduplication is keyed on `(url, role)`.

## Programmatic use

```python
from crawler.crawler import CrawlConfig, crawl, find_outcome_paths

config = CrawlConfig(
    base_url="http://localhost:3001",
    role="patient",
    login_email="sara@example.com",
    login_password="patient123",
    output_dir="crawl_output/patient",
)
graph = crawl(config)
paths = find_outcome_paths(graph, ["/patient/records"], graph.nodes[0].node_id)
```

## Graph API

`NavigationGraph` supports `add_node`, `add_edge`, `get_node`, `neighbors`,
`bfs`, `shortest_path`, `all_shortest_paths`, `paths_to_urls`, `to_dict`, and
`from_dict`. Iteration follows insertion order; serialization sorts nodes and
edges for deterministic output.

## Tests

```bash
python -m pytest backend/app/services/crawler/tests -q
```

The tests cover BFS order, shortest paths, all-equal shortest paths on a
diamond graph, exact and prefix URL matching, deterministic serialization,
round-tripping, and that `crawler.crawler` imports without Playwright.
