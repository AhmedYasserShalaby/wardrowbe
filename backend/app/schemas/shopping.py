from collections import Counter
from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.shopping import MAX_OPTIONS_PER_GAP
from app.schemas.color import ColorName
from app.utils.garment_vocabulary import TYPES


class ShoppingBudgetIn(BaseModel):
    amount: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    currency: str = Field(pattern="^[A-Z]{3}$")


class ShoppingItemIn(BaseModel):
    source_id: UUID
    gap: str = Field(min_length=1, max_length=100)
    rank: int = Field(ge=1, le=MAX_OPTIONS_PER_GAP)
    name: str = Field(min_length=1, max_length=100)
    brand: str | None = Field(None, max_length=100)
    type: str
    subtype: str | None = Field(None, max_length=50)
    primary_color: ColorName | None = None
    size: str | None = Field(None, max_length=32)
    material: str | None = Field(None, max_length=50)
    composition: str | None = Field(None, max_length=200)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    url: str = Field(max_length=500, pattern="^https?://")
    notes: str | None = Field(None, max_length=1000)
    checked_on: date
    pairs_with: list[UUID] = Field(default_factory=list, max_length=20)

    @field_validator("type")
    @classmethod
    def known_type(cls, value: str) -> str:
        if value not in TYPES:
            raise ValueError("Use a supported garment type")
        return value


class ShoppingListIn(BaseModel):
    budget: ShoppingBudgetIn
    items: list[ShoppingItemIn] = Field(max_length=100)

    @model_validator(mode="after")
    def unique_options(self) -> "ShoppingListIn":
        if len({item.source_id for item in self.items}) != len(self.items):
            raise ValueError("Each item must have a different source_id")
        if any(n > 1 for n in Counter((i.gap, i.rank) for i in self.items).values()):
            raise ValueError("Each rank can be used once per gap")
        return self


class PairedItem(BaseModel):
    id: UUID
    name: str | None
    type: str
    thumbnail_url: str | None


class ShoppingItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    gap: str
    rank: int
    name: str
    brand: str | None
    type: str
    size: str | None
    composition: str | None
    price: float
    url: str
    notes: str | None
    checked_on: date
    pairs_with: list[PairedItem]


class ShoppingListOut(BaseModel):
    budget: float | None
    spent: float
    currency: str
    items: list[ShoppingItemOut]


class BuyRequest(BaseModel):
    price: Decimal | None = Field(None, ge=0, max_digits=10, decimal_places=2)
    size: str | None = Field(None, max_length=32)


class BuyResponse(BaseModel):
    item_id: UUID
