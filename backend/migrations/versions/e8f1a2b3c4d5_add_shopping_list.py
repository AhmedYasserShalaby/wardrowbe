"""Add the shopping list and its budget."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e8f1a2b3c4d5"
down_revision: str | None = "4bc1d09ff75d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _user_id(**kwargs) -> sa.Column:
    return sa.Column(
        "user_id",
        postgresql.UUID(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        **kwargs,
    )


def upgrade() -> None:
    op.create_table(
        "shopping_budgets",
        _user_id(primary_key=True),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
    )
    op.create_table(
        "shopping_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        _user_id(),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("gap", sa.String(100), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("brand", sa.String(100)),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("subtype", sa.String(50)),
        sa.Column("primary_color", sa.String(50)),
        sa.Column("size", sa.String(32)),
        sa.Column("material", sa.String(50)),
        sa.Column("composition", sa.String(200)),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("notes", sa.Text()),
        sa.Column("checked_on", sa.Date(), nullable=False),
        sa.Column("pairs_with", postgresql.JSONB(), nullable=False),
        sa.Column("bought_on", sa.Date()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("user_id", "source_id", name="uq_shopping_items_user_source"),
        sa.CheckConstraint("rank BETWEEN 1 AND 3", name="ck_shopping_items_rank"),
    )
    op.create_index(
        "uq_shopping_items_open_gap_rank",
        "shopping_items",
        ["user_id", "gap", "rank"],
        unique=True,
        postgresql_where=sa.text("bought_on IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("shopping_items")
    op.drop_table("shopping_budgets")
