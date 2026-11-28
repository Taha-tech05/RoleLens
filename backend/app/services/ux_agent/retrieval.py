"""Top-k Nielsen chunk retrieval (cosine similarity)."""
from __future__ import annotations

import math
import re
from typing import Iterable

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

from .db import KBChunkRow, fetch_all_chunks
from .embedder import Embedder, get_embedder
from .schemas import CritiqueRequest, KBChunk, RetrievedChunk

log = get_logger("rolelens.ux_agent.retrieval")
_WS = re.compile(r"\s+")


def build_query(
    task_description: str,
    page_url: str,
    visible_text: str = "",
    elements: Iterable[object] | None = None,
) -> str:
    parts = [
        f"Task: {_WS.sub(' ', task_description or '').strip()}",
        f"Page: {page_url or ''}",
        f"Visible text: {_WS.sub(' ', visible_text or '').strip()[:1200]}",
    ]
    element_bits: list[str] = []
    for element in elements or []:
        role = getattr(element, "role", "element")
        label = getattr(element, "visible_text", "")
        if label:
            element_bits.append(f"{role}: {_WS.sub(' ', str(label)).strip()}")
    if element_bits:
        parts.append("Elements: " + " | ".join(element_bits)[:800])
    return "\n".join(parts)


def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"


def rank_chunks(
    query: str,
    chunks: list[KBChunk],
    embedder: Embedder,
    k: int = 5,
    chunk_embeddings: dict[str, list[float]] | None = None,
) -> list[RetrievedChunk]:
    """In-memory ranking used by evaluation and tests (no DB required)."""
    query_vector = embedder.embed_one(query)
    scored: list[tuple[float, KBChunk]] = []
    for chunk in chunks:
        vector = None if chunk_embeddings is None else chunk_embeddings.get(chunk.chunk_id)
        if vector is None:
            vector = embedder.embed_one(f"{chunk.heuristic_title}. {chunk.text}")
        scored.append((_cosine(query_vector, vector), chunk))
    scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
    return [
        RetrievedChunk(**chunk.model_dump(), score=round(score, 6), rank=index)
        for index, (score, chunk) in enumerate(scored[: max(0, k)], start=1)
    ]


def _row_to_chunk(row: KBChunkRow, score: float, rank: int) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=row.chunk_id,
        heuristic=row.heuristic,
        heuristic_title=row.heuristic_title,
        kind=row.kind,
        text=row.text,
        dashboard=row.dashboard,
        tags=list(row.tags or []),
        score=round(float(score), 6),
        rank=rank,
    )


def _retrieve_postgres(session: Session, query_vector: list[float], k: int) -> list[RetrievedChunk] | None:
    statement = text(
        "SELECT chunk_id, heuristic, heuristic_title, kind, text, dashboard, tags, "
        "1 - (embedding <=> CAST(:q AS vector)) AS score "
        "FROM kb_chunks ORDER BY embedding <=> CAST(:q AS vector), chunk_id LIMIT :k"
    )
    try:
        rows = session.execute(statement, {"q": _vector_literal(query_vector), "k": k}).mappings().all()
    except Exception as exc:  # pgvector unavailable/extension missing -> Python fallback
        log.warning("pgvector_retrieval_failed", extra={"error": str(exc)[:300]})
        session.rollback()  # a failed statement aborts the PostgreSQL transaction; the fallback query needs a clean one
        return None
    return [
        RetrievedChunk(
            chunk_id=row["chunk_id"],
            heuristic=row["heuristic"],
            heuristic_title=row["heuristic_title"],
            kind=row["kind"],
            text=row["text"],
            dashboard=row["dashboard"],
            tags=list(row["tags"] or []),
            score=round(float(row["score"]), 6),
            rank=index,
        )
        for index, row in enumerate(rows, start=1)
    ]


def retrieve(
    session: Session,
    query: str,
    k: int = 5,
    embedder: Embedder | None = None,
) -> list[RetrievedChunk]:
    active = embedder or get_embedder()
    query_vector = active.embed_one(query)
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        ranked = _retrieve_postgres(session, query_vector, k)
        if ranked is not None:
            return ranked

    rows = fetch_all_chunks(session)
    scored = []
    for row in rows:
        if row.embedding is None:
            continue
        scored.append((_cosine(query_vector, list(row.embedding)), row))
    scored.sort(key=lambda item: (-item[0], item[1].chunk_id))
    return [
        _row_to_chunk(row, score, index)
        for index, (score, row) in enumerate(scored[: max(0, k)], start=1)
    ]


def retrieve_for_request(
    session: Session,
    request: CritiqueRequest,
    embedder: Embedder | None = None,
) -> list[RetrievedChunk]:
    query = build_query(request.task_description, request.page_url, request.visible_text, request.elements)
    return retrieve(session, query, k=request.top_k, embedder=embedder)
