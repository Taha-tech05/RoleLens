"""log the prompt hash and prompt version with every model call (AI observability)

Idempotent: adding a column that already exists (for example after the SQL was applied by hand on Supabase) is skipped.

Revision ID: 0003
Revises: 0002
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _cols() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns("llm_calls")}


def upgrade() -> None:
    have = _cols()
    with op.batch_alter_table("llm_calls") as b:
        if "prompt_hash" not in have:
            b.add_column(sa.Column("prompt_hash", sa.String(16), nullable=True))
        if "prompt_version" not in have:
            b.add_column(sa.Column("prompt_version", sa.String(64), nullable=True))


def downgrade() -> None:
    have = _cols()
    with op.batch_alter_table("llm_calls") as b:
        if "prompt_version" in have:
            b.drop_column("prompt_version")
        if "prompt_hash" in have:
            b.drop_column("prompt_hash")
