"""Service-local ``kb_chunks`` table.

The table lives here (not in the shared ``models.py``) to respect the T6 file
constraint. It registers on the shared ``Base`` so SQLite ``create_all`` and the
Alembic migration both see it. PostgreSQL stores a real ``vector(768)``; SQLite
stores a JSON list and retrieval computes cosine in Python.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Integer, String, Text, delete, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Mapped, Session, mapped_column
from sqlalchemy.types import TypeDecorator

from app.database.models import Base, utcnow

from .embedder import DEFAULT_EMBEDDING_DIM, Embedder
from .kb_loader import chunk_sha256
from .schemas import KBChunk


class VectorType(TypeDecorator):
    """``vector(dim)`` on PostgreSQL, ``JSON`` everywhere else."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = DEFAULT_EMBEDDING_DIM):
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            from pgvector.sqlalchemy import Vector

            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return list(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return [float(x) for x in value]


class KBChunkRow(Base):
    __tablename__ = "kb_chunks"

    chunk_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    source: Mapped[str] = mapped_column(String(32), default="nielsen")
    heuristic: Mapped[str] = mapped_column(String(8), index=True)
    heuristic_title: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)
    dashboard: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags: Mapped[list | None] = mapped_column(JSON, default=list)
    embedding: Mapped[list | None] = mapped_column(VectorType(DEFAULT_EMBEDDING_DIM))
    embedding_model: Mapped[str] = mapped_column(String(64))
    embedding_dim: Mapped[int] = mapped_column(Integer)
    content_sha256: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def ensure_kb_table(engine: Engine) -> None:
    """Create the table on SQLite; on PostgreSQL require the reviewed migration."""
    if engine.dialect.name == "sqlite":
        KBChunkRow.__table__.create(engine, checkfirst=True)
        return
    if "kb_chunks" not in inspect(engine).get_table_names():
        raise RuntimeError(
            "kb_chunks is missing. Run `alembic upgrade head` only after the team confirms "
            "the shared Supabase database is ready."
        )


def upsert_chunks(
    session: Session,
    chunks: list[KBChunk],
    embeddings: list[list[float]],
    embedder: Embedder,
    recreate: bool = False,
) -> int:
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")
    if recreate:
        session.execute(delete(KBChunkRow))
    for chunk, embedding in zip(chunks, embeddings):
        if len(embedding) != embedder.dim:
            raise ValueError(f"{chunk.chunk_id}: embedding has {len(embedding)} dims, expected {embedder.dim}")
        existing = session.get(KBChunkRow, chunk.chunk_id)
        values = {
            "source": "nielsen",
            "heuristic": chunk.heuristic,
            "heuristic_title": chunk.heuristic_title,
            "kind": chunk.kind,
            "text": chunk.text,
            "dashboard": chunk.dashboard,
            "tags": list(chunk.tags),
            "embedding": embedding,
            "embedding_model": embedder.model,
            "embedding_dim": embedder.dim,
            "content_sha256": chunk_sha256(chunk),
        }
        if existing is None:
            session.add(KBChunkRow(chunk_id=chunk.chunk_id, **values))
        else:
            for key, value in values.items():
                setattr(existing, key, value)
    session.flush()
    return len(chunks)


def fetch_all_chunks(session: Session) -> list[KBChunkRow]:
    return list(session.query(KBChunkRow).order_by(KBChunkRow.chunk_id).all())


def count_chunks(session: Session) -> int:
    return int(session.query(KBChunkRow).count())


def delete_all_chunks(session: Session) -> None:
    session.execute(delete(KBChunkRow))
