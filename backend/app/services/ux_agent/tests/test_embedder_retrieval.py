"""Deterministic hash embedder and SQLite-backed retrieval."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.ux_agent.db import count_chunks, upsert_chunks
from app.services.ux_agent.embedder import DEFAULT_EMBEDDING_DIM, HashingEmbedder, get_embedder
from app.services.ux_agent.kb_loader import load_kb
from app.services.ux_agent.retrieval import rank_chunks, retrieve, retrieve_for_request
from app.services.ux_agent.schemas import CritiqueRequest


def _embed_texts(chunks, embedder):
    return embedder.embed([f"{chunk.heuristic_title}. {chunk.text}" for chunk in chunks])


def test_hash_embedder_is_deterministic_with_expected_shape():
    embedder = HashingEmbedder()
    first = embedder.embed_one("jargon and confusing labels")
    second = embedder.embed_one("jargon and confusing labels")
    assert first == second
    assert len(first) == DEFAULT_EMBEDDING_DIM == 768
    assert any(value != 0.0 for value in first)
    assert embedder.embed(["a", "b"]) == [embedder.embed_one("a"), embedder.embed_one("b")]
    assert get_embedder().dim == DEFAULT_EMBEDDING_DIM


def test_rank_chunks_puts_n2_first_for_jargon_query():
    chunks = load_kb()
    ranked = rank_chunks("jargon and confusing labels", chunks, get_embedder(), k=3)
    assert len(ranked) == 3
    assert ranked[0].heuristic == "N2"
    assert ranked[0].rank == 1


def test_upsert_then_retrieve_from_sqlite(db):
    chunks = load_kb()
    embedder = get_embedder()
    vectors = _embed_texts(chunks, embedder)
    with Session(db) as session:
        assert upsert_chunks(session, chunks, vectors, embedder) == 45
        session.commit()
        assert count_chunks(session) == 45

        results = retrieve(session, "jargon and confusing labels", k=3, embedder=embedder)
        assert len(results) == 3
        assert results[0].chunk_id == "N2-01"
        assert all(chunk.score is not None for chunk in results)


def test_retrieve_for_request_respects_top_k(db):
    chunks = load_kb()
    embedder = get_embedder()
    with Session(db) as session:
        upsert_chunks(session, chunks, _embed_texts(chunks, embedder), embedder)
        session.commit()

        request = CritiqueRequest(
            dashboard="dashboard_a",
            role="clinician",
            task_description="Find the booking form with jargon labels",
            page_url="http://localhost/dashboard-a",
            visible_text="Book appointment jargon",
            top_k=2,
        )
        results = retrieve_for_request(session, request, embedder=embedder)
        assert len(results) == 2
