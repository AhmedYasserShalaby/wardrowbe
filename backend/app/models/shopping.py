import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

MAX_OPTIONS_PER_GAP = 3


class ShoppingBudget(Base):
    __tablename__ = "shopping_budgets"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)


class ShoppingItem(Base):
    """A piece the user might buy. It becomes a ClothingItem only once it is bought."""

    __tablename__ = "shopping_items"
    __table_args__ = (
        UniqueConstraint("user_id", "source_id", name="uq_shopping_items_user_source"),
        CheckConstraint(f"rank BETWEEN 1 AND {MAX_OPTIONS_PER_GAP}", name="ck_shopping_items_rank"),
        # With the rank check, this caps the open options for one gap.
        Index(
            "uq_shopping_items_open_gap_rank",
            "user_id",
            "gap",
            "rank",
            unique=True,
            postgresql_where=text("bought_on IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    gap: Mapped[str] = mapped_column(String(100), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    subtype: Mapped[str | None] = mapped_column(String(50))
    primary_color: Mapped[str | None] = mapped_column(String(50))
    size: Mapped[str | None] = mapped_column(String(32))
    material: Mapped[str | None] = mapped_column(String(50))
    composition: Mapped[str | None] = mapped_column(String(200))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    checked_on: Mapped[date] = mapped_column(Date, nullable=False)
    # Source ids of owned pieces, resolved against ClothingItem.upload_key when listed.
    pairs_with: Mapped[list[str]] = mapped_column(JSONB, default=list, nullable=False)

    bought_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
