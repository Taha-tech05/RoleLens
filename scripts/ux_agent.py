"""CLI for the T6 UX agent: KB ingest, LLM preflight, single critique, dataset evaluation.

Examples:
  python scripts/ux_agent.py ingest-kb
  python scripts/ux_agent.py preflight
  python scripts/ux_agent.py critique --dom artifacts/dom/dashboard_a.html \
      --task-description "Book an appointment" --role patient
  python scripts/ux_agent.py evaluate \
      --dataset eval/datasets/ux_critique/ux_critique_set_v0.1.0-synthetic.json \
      --out eval/results/ux_agent --limit 5

Every model call goes through ``LLMClient`` so it is logged to ``llm_calls``.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _boot import boot  # noqa: E402

# Vision-ish model ids Groq exposes; the probe filters provider ids through these.
_VISION_HINTS = ("vision", "llama-4", "scout", "maverick", "qwen", "gemma")
_NON_VISION_HINTS = ("guard", "whisper", "tts", "embed", "gpt-oss", "instant", "versatile", "tool-use")
_MAX_CANDIDATES = 8


def _boot(database_url: str | None):
    """Register the service-local ``kb_chunks`` table before ``ensure_schema`` runs."""
    from app.services.ux_agent import db as _ux_db  # noqa: F401

    boot(database_url)


def _is_vision_candidate(model_id: str) -> bool:
    lowered = model_id.lower()
    if any(hint in lowered for hint in _NON_VISION_HINTS):
        return False
    return any(hint in lowered for hint in _VISION_HINTS)


def cmd_ingest_kb(args: argparse.Namespace) -> int:
    from app.database.connection import get_engine, session_scope
    from app.services.ux_agent.db import ensure_kb_table, upsert_chunks
    from app.services.ux_agent.embedder import get_embedder
    from app.services.ux_agent.kb_loader import load_kb, validate_kb

    _boot(args.database_url)

    chunks = load_kb(args.kb)
    errors = validate_kb(chunks)
    if errors:
        print("KB validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    engine = get_engine()
    ensure_kb_table(engine)

    embedder = get_embedder()
    embeddings = embedder.embed([chunk.text for chunk in chunks])
    with session_scope() as session:
        count = upsert_chunks(session, chunks, embeddings, embedder, recreate=args.recreate)

    print(f"upserted {count} chunks (embedder={embedder.model}, dim={embedder.dim})")
    return 0


def cmd_preflight(args: argparse.Namespace) -> int:
    import openai

    from app.core.config import get_settings
    from app.services.llm.client import LLMClient
    from app.services.ux_agent.screenshot import tiny_png

    _boot(args.database_url)
    settings = get_settings()

    if settings.llm_provider.lower() != "openai" or not settings.openai_base_url:
        print(
            "preflight needs LLM_PROVIDER=openai and OPENAI_BASE_URL set "
            "(e.g. Groq's OpenAI-compatible endpoint).",
            file=sys.stderr,
        )
        return 1
    if not settings.openai_api_key:
        print("preflight needs OPENAI_API_KEY set.", file=sys.stderr)
        return 1

    try:
        client = openai.OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
        model_ids = [model.id for model in client.models.list().data]
    except Exception as exc:
        print(f"could not list provider models: {type(exc).__name__}: {exc}", file=sys.stderr)
        print("Set LLM_MODEL manually to a known vision model and rerun.", file=sys.stderr)
        return 1

    candidates = [model_id for model_id in model_ids if _is_vision_candidate(model_id)][:_MAX_CANDIDATES]
    if not candidates:
        print("no plausible vision models found in the provider model list.", file=sys.stderr)
        print("Set LLM_MODEL manually to a known vision model and rerun.", file=sys.stderr)
        return 1

    prompt = [{"role": "user", "content": "Describe this image in one word."}]
    for candidate in candidates:
        probe = LLMClient(
            settings=settings.model_copy(update={"llm_model": candidate, "llm_model_version": candidate})
        )
        try:
            probe.complete(
                system="You are a vision capability probe. Answer with one word.",
                messages=prompt,
                component="ux_agent",
                max_tokens=8,
                temperature=0.0,
                images=[tiny_png()],
            )
        except Exception as exc:
            print(f"  {candidate}: FAILED {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        print(f"LLM_MODEL={candidate}")
        print("PREFLIGHT_OK")
        return 0

    print("no candidate model accepted an image prompt.", file=sys.stderr)
    print("Set LLM_MODEL manually to a vision model and rerun.", file=sys.stderr)
    return 1


def cmd_critique(args: argparse.Namespace) -> int:
    from app.database.connection import session_scope
    from app.services.ux_agent.builder import UXAgentError, critique
    from app.services.ux_agent.dom_view import load_dom_view
    from app.services.ux_agent.schemas import CritiqueRequest

    _boot(args.database_url)

    visible_text, elements = load_dom_view(args.dom)
    page_url = args.page_url or f"file://{Path(args.dom).resolve().as_posix()}"
    request = CritiqueRequest(
        dashboard=args.dashboard,
        role=args.role,
        task_description=args.task_description,
        page_url=page_url,
        visible_text=visible_text,
        elements=elements,
        task_id=args.task_id,
        screenshot_path=args.screenshot,
        top_k=args.top_k,
    )

    try:
        with session_scope() as session:
            response = critique(request, session=session)
    except UXAgentError as exc:
        print(f"UX agent error: {exc}", file=sys.stderr)
        return 2

    print(response.model_dump_json(indent=2))
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    from app.services.llm.client import LLMClient
    from app.services.ux_agent.embedder import get_embedder
    from app.services.ux_agent.evaluation import evaluate_dataset
    from app.services.ux_agent.kb_loader import load_kb, validate_kb

    _boot(args.database_url)

    chunks = load_kb()
    errors = validate_kb(chunks)
    if errors:
        print("KB validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 2

    embedder = get_embedder()
    client = LLMClient()
    metrics = evaluate_dataset(
        args.dataset,
        chunks,
        embedder=embedder,
        client=client,
        k=args.k,
        out_dir=args.out,
        limit=args.limit,
        screenshot_root=args.screenshot_root,
    )

    retrieval = metrics["retrieval"]
    critique = metrics["critique"]
    print(f"output_dir={Path(args.out).resolve()}")
    print(f"preliminary={metrics['preliminary']} n_screens={metrics['n_screens']}")
    print(
        f"retrieval hit@k={retrieval['hit_at_k']} "
        f"chunk_recall@k={retrieval['chunk_recall_at_k']} n_labelled={retrieval['n_labelled']}"
    )
    print(
        f"critique precision={critique['precision']} recall={critique['recall']} "
        f"f1={critique['f1']} clean_fp_rate={critique['clean_false_positive_rate']}"
    )
    print(
        f"groundedness dropped={metrics['groundedness']['dropped']} "
        f"flagged={metrics['groundedness']['flagged']} image_skipped={metrics['image_skipped_count']}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="T6 UX agent: KB ingest, preflight, critique, evaluation.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest-kb", help="validate the Nielsen KB, embed it, and upsert kb_chunks.")
    ingest.add_argument("--kb", default=None, help="path to the KB JSON (default: kb/nielsen.json).")
    ingest.add_argument("--database-url", default=None, help="override DATABASE_URL for this run.")
    ingest.add_argument("--recreate", action="store_true", help="delete existing kb_chunks before upserting.")
    ingest.set_defaults(func=cmd_ingest_kb)

    preflight = subparsers.add_parser("preflight", help="probe the configured provider for a vision model.")
    preflight.add_argument("--database-url", default=None, help="override DATABASE_URL for this run.")
    preflight.set_defaults(func=cmd_preflight)

    critique = subparsers.add_parser("critique", help="run one retrieval-grounded VLM critique on a saved DOM.")
    critique.add_argument("--dom", required=True, help="path to a saved Dashboard A HTML file.")
    critique.add_argument("--task-description", required=True, help="what the user is trying to do.")
    critique.add_argument("--role", required=True, help="user role, e.g. patient or instructor.")
    critique.add_argument("--task-id", default=None, help="optional task id recorded on findings.")
    critique.add_argument("--screenshot", default=None, help="optional screenshot path for the VLM.")
    critique.add_argument("--dashboard", default="dashboard_a", help="dashboard id (default: dashboard_a).")
    critique.add_argument("--page-url", default=None, help="page URL; defaults to file://<dom>.")
    critique.add_argument("--top-k", type=int, default=5, help="retrieved KB chunks (default: 5).")
    critique.add_argument("--database-url", default=None, help="override DATABASE_URL for this run.")
    critique.set_defaults(func=cmd_critique)

    evaluate = subparsers.add_parser("evaluate", help="evaluate retrieval and critique on a labelled set.")
    evaluate.add_argument("--dataset", required=True, help="path to the evaluation dataset JSON.")
    evaluate.add_argument("--out", required=True, help="directory for metrics.json and CSV outputs.")
    evaluate.add_argument("--limit", type=int, default=None, help="only critique the first N items.")
    evaluate.add_argument("--k", type=int, default=5, help="retrieved KB chunks (default: 5).")
    evaluate.add_argument("--screenshot-root", default=None, help="root for relative screenshot paths.")
    evaluate.add_argument("--database-url", default=None, help="override DATABASE_URL for this run.")
    evaluate.set_defaults(func=cmd_evaluate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
