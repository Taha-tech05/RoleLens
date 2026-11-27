# Persona spec builder (T5)

This service turns an owner form plus an optional crawl summary into draft persona specs. It never writes to the `Persona` or `Task` tables; an owner reviews and confirms every draft.

## Public API

- `build_persona_spec(form, crawl_summary, level, client=None)` returns one `PersonaDraft`.
- `draft_all(form, crawl_summary=None, levels=None, suggest_tasks=True, client=None)` returns one `DraftResponse` with drafts and model call ids. Default levels are `low` and `high`.

The client may be any object exposing `complete(system, messages, component, run_id, attempt, temperature, max_tokens)` and returning an object with `.text` and `.call_id`. The default is the shared `LLMClient`.

## Prompt scope

The model is asked only for `constraints`, `narrative`, and (when enabled) `suggested_tasks`. Identity fields are filled deterministically from the owner form and level; drafts always start with `confirmed_by_owner=False`. Owner and crawl context is serialized as data inside `<untrusted_page_data>` markers.

One model call is made per level. Invalid JSON or schema validation triggers exactly one repair call with the error in a follow-up user message; a second failure raises `ValueError`.

## Generated tasks and outcomes

Generated outcomes are accepted only when `normalize_expected_outcome` validates them as `url` or `text`, and their value is grounded in the crawl summary. A `url` path must appear in `page_paths`; a `text` value must appear in `notable_labels` or `page_titles`. Anything else becomes `expected_outcome=None` with `needs_owner_outcome=True`. This service never emits `judge` or `db` outcomes.

## Crawl summaries

`summarize_crawl(graph, role, task_descriptions=None, max_pages=12, max_labels=30)` accepts a `NavigationGraph` or a `{"nodes": [...], "edges": [...]}` dict. Titles, URL paths, and edge labels are deduplicated, sorted, and truncated deterministically.

## Evaluation helpers

- `validate_persona_spec_dataset(ds)` checks the `persona_spec` dataset contract, coverage, and absence of `judge` in `prompt_view`.
- `field_accuracy(predictions, gold)` scores common item ids overall, by field prefix, and by unweighted macro average.

Run the focused tests from `backend`:

```sh
python -m pytest app/services/persona_spec_builder/tests -q
```
