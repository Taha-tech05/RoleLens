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

## Analyzer format (`--analysis-out`)

`NavigationGraph.to_dict()` emits:

```json
{
  "nodes": [{"node_id": "patient-abc", "url": "http://localhost:3001/patient", "role": "patient", "depth": 0, "title": "Dashboard"}],
  "edges": [{"source_id": "patient-abc", "target_id": "patient-def", "action_type": "navigate", "selector": "a", "label": "Records"}]
}
```

The A8 analyzer (`app.services.evaluation.metrics.NavigationGraph`, loaded via
`scripts/analyze_results.py --nav-graph`) expects:

```json
{
  "edges": [{"from": "patient-abc", "to": "patient-def"}],
  "tasks": {"DA-PAT-01": {"start": "patient-abc", "targets": ["patient-def"]}}
}
```

`crawler.analysis_format.to_analysis_dict(graph, tasks)` converts crawler node
IDs/URLs into that format:

- Edges are deduplicated and sorted by `(from, to)`.
- Task starts/targets may be node IDs, full URLs, or paths. Resolution is
  deterministic: exact node ID, exact URL, normalized exact path, then path
  prefix (shortest path first, ties by node ID).
- Duplicate targets are removed; task keys and targets are sorted.
- Unresolvable references are dropped and reported under a top-level
  `"unresolved"` map, e.g. `{"DA-PAT-05": {"targets": ["/login"]}}`.

CLI flags (all optional; without `--analysis-out` the CLI behaves exactly as
before):

- `--analysis-out PATH` — also write the analyzer-format JSON to `PATH`.
- `--tasks PATH` — task-list JSON (a list, or `{"tasks": [...]}`). Only tasks
  with `expected_outcome.type == "url"` become analyzer tasks; the start is the
  role landing page (`/<role>`) and the target is `expected_outcome.value`.
- `--start-url URL` — override the role landing page for every task.

With no `--tasks`, tasks are built from `--outcome-url` values (start defaults
to `/<role>`). With neither, `"tasks"` is empty.

## Live crawl: Dashboard A

Prerequisites in an environment where installing browsers is allowed. Terminal
1, from the repository root, starts the dashboard:

```bash
cd dashboards/dashboard_a_clinic
npm install
npm run dev
```

Terminal 2, from the repository root, installs the crawler dependency and
browser:

```bash
python -m pip install -r backend/app/services/crawler/requirements.txt
python -m playwright install chromium
```

Then, in terminal 2 (the dashboard must be serving on `http://localhost:3001`):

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
  --output-dir crawl_output/dashboard_a/patient \
  --tasks data/planted_issues/dashboard_a/tasks.json \
  --start-url http://localhost:3001/patient \
  --analysis-out crawl_output/dashboard_a/patient/analysis_graph.json
```

```bash
python backend/app/services/crawler/cli.py \
  --base-url http://localhost:3001 \
  --role doctor \
  --email lina@clinic.example \
  --password doctor123 \
  --start-path /login \
  --outcome-url /doctor/patients \
  --max-pages 25 \
  --max-depth 3 \
  --output-dir crawl_output/dashboard_a/doctor \
  --tasks data/planted_issues/dashboard_a/tasks.json \
  --start-url http://localhost:3001/doctor \
  --analysis-out crawl_output/dashboard_a/doctor/analysis_graph.json
```

Omit `--start-url` to use the `/<role>` default. Crawls are role-specific:
tasks for the other role (and sign-out targets such as `/login` when the login
page is not in the graph) appear under `"unresolved"`.

Feed the exported file to the analyzer:

```bash
python scripts/analyze_results.py \
  --results experiments/<run>/results.csv \
  --out experiments/<run>/analysis \
  --nav-graph crawl_output/dashboard_a/patient/analysis_graph.json
```

### Login and sign-out behaviour

Login waits for the page to finish loading, verifies that the login form is gone, retries once and
otherwise fails (CLI exit code 1). Sign-out controls (label, link, `aria-label` or `title` matching
log/sign out or off) are clicked only after every other page has been crawled; their edges are then added
for each page that shows them, and the signed-out page is not expanded. If the session is lost mid-crawl,
the crawler logs in again. Controls that end a session under another name are not detected.

The live crawl of Dashboard A has been run for both roles with these commands.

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
