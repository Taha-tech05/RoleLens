"""kb_chunks table for the T6 UX agent RAG

Revision ID: 0002
Revises: 0001

PostgreSQL stores a real ``vector(768)``; every other dialect (SQLite dev/tests)
stores the embedding as JSON. ``pgvector`` is imported only on PostgreSQL so the
migration still runs without the package installed.
"""
from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def _embedding_type() -> sa.types.TypeEngine:
    if op.get_bind().dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        return Vector(768)
    return sa.JSON()


def upgrade() -> None:
    op.create_table(
        "kb_chunks",
        sa.Column("chunk_id", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="nielsen"),
        sa.Column("heuristic", sa.String(length=8), nullable=False),
        sa.Column("heuristic_title", sa.String(length=128), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("dashboard", sa.String(length=64), nullable=True),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("embedding", _embedding_type(), nullable=True),
        sa.Column("embedding_model", sa.String(length=64), nullable=False),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("chunk_id"),
    )
    op.create_index(op.f("ix_kb_chunks_heuristic"), "kb_chunks", ["heuristic"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_kb_chunks_heuristic"), table_name="kb_chunks")
    op.drop_table("kb_chunks")
