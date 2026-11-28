# UX Agent (T6)

Nielsen-grounded usability critique for one dashboard screen, with retrieval-augmented
grounding. It is a supporting analysis branch — it does **not** judge task success and
does **not** replace axe-core or the deterministic detectors.

## Pipeline

```
kb/nielsen.json
  -> load_kb + validate_kb            (45 chunks, N1..N10, 4 kinds each)
  -> get_embedder().embed(texts)      (hash-768, deterministic)
  -> ensure_kb_table + upsert_chunks  (SQLite: auto-create; PostgreSQL: migration 0002)
  -> retrieve_for_request(...)        (top-k cosine over kb_chunks)
  -> LLMClient.complete(...)          (VLM sees visible text, elements, optional image)
  -> check_groundedness(...)          (citations must be retrieved chunk ids)
  -> FindingSchema                    (source="ux_agent", category="usability")
```

Retrieval builds a query from the task description, page URL, visible text, and element
labels. PostgreSQL uses `embedding <=> query` when pgvector is available; SQLite (and
PostgreSQL without pgvector) falls back to cosine in Python.

Grounding drops findings with no citation or unknown chunk ids, flags heuristic
mismatches/partially ungrounded citations, remaps unknown elements to `page`, and caps
findings at 5 per screen. All surviving findings are returned as `FindingSchema` with
`source="ux_agent"`; they are **not** written to the `findings` table by this service.

## API

`POST /ux-agent/critique` accepts a `CritiqueRequest` and returns `UXCritiqueResponse`:

- `findings` — grounded `FindingSchema` list
- `dropped` / `flagged` — grounding issues with reasons
- `retrieval` — the exact top-k chunks the model was allowed to cite
- `counts` — proposal/keep/drop/flag counts plus `image_skipped` / `image_skip_reason`
- `llm_call_ids` — ids of the logged `llm_calls`

The route maps `UXAgentError` to HTTP 502 and bad request values to HTTP 400.

## CLI

All commands bootstrap `backend/` through `scripts/_boot.py`. Pass `--database-url` to
target another DB for a single run; otherwise `DATABASE_URL` is used.

```bash
# 1. Validate, embed, and upsert the Nielsen KB
python scripts/ux_agent.py ingest-kb
python scripts/ux_agent.py ingest-kb --recreate --database-url sqlite:///./tmp_ux.db

# 2. Probe the configured provider for a working vision model (Groq/OpenAI-compatible)
python scripts/ux_agent.py preflight

# 3. Critique one saved Dashboard A DOM
python scripts/ux_agent.py critique \
  --dom artifacts/dom/dashboard_a.html \
  --task-description "Book an appointment for next Tuesday" \
  --role patient \
  --task-id TASK-1 \
  --screenshot artifacts/screens/dashboard_a.png \
  --top-k 5

# 4. Evaluate retrieval + critique on a labelled set
python scripts/ux_agent.py evaluate \
  --dataset eval/datasets/ux_critique/ux_critique_set_v0.1.0-synthetic.json \
  --out eval/results/ux_agent \
  --limit 5 \
  --k 5 \
  --screenshot-root eval
```

`ingest-kb` exits 2 if KB validation fails and prints every error. `critique` exits 2 on
`UXAgentError` (including unrecoverable JSON/validation failures after one repair attempt).
`preflight` prints per-candidate failures, then exactly `LLM_MODEL=<id>` and
`PREFLIGHT_OK` on the first model that accepts an image; it exits 1 with manual-setup
guidance if none works. It never writes `.env` and never mutates the process environment.

### Database

- **SQLite (dev/tests):** `ensure_kb_table` creates `kb_chunks` directly.
- **PostgreSQL:** apply the reviewed migration `0002_kb_chunks.py` (`alembic upgrade head`)
  only after the team confirms the shared database is ready. `ensure_kb_table` refuses to
  create the table on PostgreSQL and raises instead. Do not run it against Supabase on
  your own.

## Embeddings

`get_embedder()` currently returns `HashingEmbedder` (`hash-768`): signed feature hashing
over unigrams + bigrams, L2-normalised, 768 dims. It is deterministic, offline, and needs
no API call. The 768-dim shape intentionally matches `nomic-embed-text-v1.5`, which is the
A4 upgrade; switching would require a parallel embedding call path (the shared `LLMClient`
is chat-only) and re-ingesting the KB. Override with `UX_EMBEDDING_DIM` only for tests.

## Images

`prepare_image` reads the screenshot, skips it when it cannot be used, and resizes with
Pillow only if the file exceeds `UX_MAX_IMAGE_MB` (default 4 MB). Skip reasons recorded in
`counts.image_skip_reason`:

- `no_screenshot` — no path supplied
- `missing_file` — path does not exist
- `too_large_no_pillow` — over limit and Pillow is not installed
- `unreadable_image` — Pillow could not decode it
- `too_large` — still over limit after downscaling

A skipped image does not fail the critique; the VLM just works from text + elements.

## Evaluation

`evaluate_dataset` writes `metrics.json`, `per_screen.csv`, `retrieval.csv`, and
`per_heuristic.csv` to `--out`, and returns the same metrics dict.

Retrieval:

- `hit_at_k` — labelled item's heuristic appears in the top-k
- `chunk_recall_at_k` — share of that heuristic's chunks retrieved
- `by_heuristic` breakdown; clean (`none`) items are excluded from these averages

Critique:

- `tp`, `fp`, `fn`, `precision`, `recall`, `f1`
- `clean_false_positive_rate` — clean screens where any finding was reported
- `by_heuristic` precision/recall/f1
- `groundedness` dropped/flagged totals and `by_reason`
- `image_skipped_count`

`preliminary` defaults to true when the dataset is marked `is_synthetic` or its path
contains `preliminary`; it is reported in the metrics. The evaluator never invents labels —
only the dataset's `heuristic` field is used.

## Limitations

- **Nielsen only.** No WCAG/axe rules; accessibility is a separate branch.
- **Dashboard A only.** The DOM view targets the clinic dashboard structure.
- **No finding persistence.** Findings are returned in the API/CLI response, not saved to
  the database.
- **Retrieval quality depends on the hash embedder.** Nomic embeddings are the A4 upgrade.
- **One screen per call.** No navigation graph or multi-step flow reasoning.
