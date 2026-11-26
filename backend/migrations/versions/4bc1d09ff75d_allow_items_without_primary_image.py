"""Allow wardrobe records without a primary photo."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "4bc1d09ff75d"
down_revision: str | None = "a7d3c9e1f5b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("clothing_items", "image_path", existing_type=sa.String(500), nullable=True)
    op.execute("UPDATE clothing_items SET image_path = NULL WHERE image_path = ''")


def downgrade() -> None:
    # The previous schema uses a non-null string. Keep the records and their missing photos.
    op.execute("UPDATE clothing_items SET image_path = '' WHERE image_path IS NULL")
    op.alter_column("clothing_items", "image_path", existing_type=sa.String(500), nullable=False)
