from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.item import ClothingItem
from app.models.shopping import ShoppingBudget, ShoppingItem
from app.models.user import User
from app.schemas.item import ItemCreate, ItemTags
from app.schemas.shopping import (
    BuyRequest,
    PairedItem,
    ShoppingItemOut,
    ShoppingListIn,
    ShoppingListOut,
)
from app.services.item_service import ItemService
from app.utils.signed_urls import sign_optional
from app.utils.timezone import get_user_today

DEFAULT_CURRENCY = "EUR"


def _upload_keys(source_id: str) -> tuple[str, str]:
    """An owned piece came from either the inventory import or this list."""
    return f"inventory:{source_id}", f"shopping:{source_id}"


class ShoppingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_list(self, user_id: UUID) -> ShoppingListOut:
        budget = await self.db.get(ShoppingBudget, user_id)
        spent = await self.db.scalar(
            select(func.coalesce(func.sum(ShoppingItem.price), 0)).where(
                ShoppingItem.user_id == user_id, ShoppingItem.bought_on.is_not(None)
            )
        )
        rows = list(
            await self.db.scalars(
                select(ShoppingItem)
                .where(ShoppingItem.user_id == user_id, ShoppingItem.bought_on.is_(None))
                .order_by(ShoppingItem.position, ShoppingItem.rank)
            )
        )
        owned = await self._owned_by_key(user_id, rows)
        return ShoppingListOut(
            budget=budget.amount if budget else None,
            spent=spent,
            currency=budget.currency if budget else DEFAULT_CURRENCY,
            items=[
                ShoppingItemOut(
                    **{
                        field: getattr(row, field)
                        for field in ShoppingItemOut.model_fields
                        if field != "pairs_with"
                    },
                    pairs_with=[
                        owned[key]
                        for source_id in row.pairs_with
                        for key in _upload_keys(source_id)
                        if key in owned
                    ],
                )
                for row in rows
            ],
        )

    async def _owned_by_key(self, user_id: UUID, rows: list[ShoppingItem]) -> dict[str, PairedItem]:
        keys = {key for row in rows for sid in row.pairs_with for key in _upload_keys(sid)}
        if not keys:
            return {}
        items = await self.db.scalars(
            select(ClothingItem).where(
                ClothingItem.user_id == user_id,
                ClothingItem.upload_key.in_(keys),
                ClothingItem.is_archived.is_(False),
            )
        )
        return {
            item.upload_key: PairedItem(
                id=item.id,
                name=item.name,
                type=item.type,
                thumbnail_url=sign_optional(item.thumbnail_path, item.image_path),
            )
            for item in items
        }

    async def replace_open(self, user_id: UUID, data: ShoppingListIn) -> None:
        """Swap the open options for a new list. Bought pieces stay and are never reopened."""
        await self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        await self.db.merge(ShoppingBudget(user_id=user_id, **data.budget.model_dump()))
        await self.db.execute(
            delete(ShoppingItem).where(
                ShoppingItem.user_id == user_id, ShoppingItem.bought_on.is_(None)
            )
        )
        bought = set(
            await self.db.scalars(
                select(ShoppingItem.source_id).where(ShoppingItem.user_id == user_id)
            )
        )
        # Gaps keep the order they were sent in, which is the order to buy them.
        gaps = list(dict.fromkeys(item.gap for item in data.items))
        for item in data.items:
            if item.source_id in bought:
                continue
            values = item.model_dump(exclude={"pairs_with"})
            self.db.add(
                ShoppingItem(
                    user_id=user_id,
                    position=gaps.index(item.gap),
                    pairs_with=[str(sid) for sid in item.pairs_with],
                    **values,
                )
            )
        await self.db.flush()

    async def buy(self, user: User, shopping_id: UUID, data: BuyRequest) -> ClothingItem | None:
        """Move an open option into the wardrobe and drop the others for its gap.

        None when it is missing or already bought.
        """
        row = await self.db.scalar(
            select(ShoppingItem)
            .where(
                ShoppingItem.id == shopping_id,
                ShoppingItem.user_id == user.id,
                ShoppingItem.bought_on.is_(None),
            )
            .with_for_update()
        )
        if row is None:
            return None

        today = get_user_today(user)
        if data.price is not None:
            row.price = data.price
        if data.size is not None:
            row.size = data.size
        row.bought_on = today
        await self.db.flush()
        await self.db.execute(
            delete(ShoppingItem).where(
                ShoppingItem.user_id == user.id,
                ShoppingItem.gap == row.gap,
                ShoppingItem.bought_on.is_(None),
            )
        )

        tags = {"size": row.size, "material": row.material, "source_url": row.url}
        details = {
            "name": row.name,
            "brand": row.brand,
            "type": row.type,
            "subtype": row.subtype,
            "notes": row.composition,
            "purchase_date": today,
            "purchase_price": row.price,
            "tags": ItemTags(**{key: value for key, value in tags.items() if value}),
        }
        if row.primary_color:
            details |= {"primary_color": row.primary_color, "colors": [row.primary_color]}
        return await ItemService(self.db).create(
            user.id,
            ItemCreate(**details),
            image_paths=None,
            upload_key=_upload_keys(str(row.source_id))[1],
        )
