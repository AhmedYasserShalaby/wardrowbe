"""Import a local inventory file into an existing Wardrowbe account."""

import argparse
import asyncio
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_maker, engine
from app.models import ClothingItem, User
from app.schemas.item import ItemCreate
from app.services.item_service import ItemService
from app.utils.garment_vocabulary import TYPES


class OwnedItem(ItemCreate):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, str_strip_whitespace=True)

    source_id: UUID
    ownership_status: Literal["owned"]
    type: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    favorite: bool | None = None

    @field_validator("type")
    @classmethod
    def known_type(cls, value: str) -> str:
        if value not in TYPES:
            raise ValueError("Use a supported garment type")
        return value


class Inventory(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    version: Literal[1]
    items: list[OwnedItem] = Field(min_length=1)

    @field_validator("items")
    @classmethod
    def unique_source_ids(cls, items: list[OwnedItem]) -> list[OwnedItem]:
        if len({item.source_id for item in items}) != len(items):
            raise ValueError("Each item must have a different source_id")
        return items


async def import_owned_items(db: AsyncSession, owner_id: UUID, inventory: Inventory) -> int:
    """Create rows absent from this account, without overwriting live item data."""
    # Serialize imports for this owner. The upload-key unique index is the database backstop.
    owner = await db.scalar(select(User.id).where(User.id == owner_id).with_for_update())
    if owner is None:
        raise ValueError("The specified wardrobe account does not exist")

    items_by_key = {f"inventory:{item.source_id}": item for item in inventory.items}
    present = set(
        await db.scalars(
            select(ClothingItem.upload_key).where(
                ClothingItem.user_id == owner_id,
                ClothingItem.upload_key.in_(items_by_key),
            )
        )
    )

    service = ItemService(db)
    created = 0
    for key, item in items_by_key.items():
        if key in present:
            continue
        details = ItemCreate.model_validate(
            item.model_dump(
                exclude={"source_id", "ownership_status"}, exclude_none=True, exclude_unset=True
            )
        )
        await service.create(owner_id, details, image_paths=None, upload_key=key)
        created += 1
    return created


async def run_import(owner_id: UUID, inventory: Inventory) -> int:
    try:
        async with async_session_maker.begin() as db:
            return await import_owned_items(db, owner_id, inventory)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", required=True, type=UUID)
    parser.add_argument("--file", required=True, type=Path)
    args = parser.parse_args()

    try:
        inventory = Inventory.model_validate_json(args.file.read_text(encoding="utf-8"))
        created = asyncio.run(run_import(args.user_id, inventory))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")

    print(f"Added {created} owned items; skipped {len(inventory.items) - created} existing items.")


if __name__ == "__main__":
    main()
