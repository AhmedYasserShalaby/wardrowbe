"""Picks the looks to offer today and records the one that gets worn."""

from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.outfit import (
    FamilyOutfitRating,
    Outfit,
    OutfitItem,
    OutfitSource,
    OutfitStatus,
    UserFeedback,
)
from app.models.user import User
from app.services.item_service import ItemService
from app.services.studio_service import load_full_outfit
from app.utils.timezone import get_user_today

LOOK_BACK = timedelta(days=60)
LOOK_AHEAD = timedelta(days=7)
# A look worn this recently is not offered again.
REST = timedelta(days=2)
MAX_LOOKS = 12
JACKET_BELOW_C = 15
OUTER_LAYERS = {"jacket", "coat", "blazer"}
DECLINED = (OutfitStatus.rejected, OutfitStatus.skipped)


def _item_ids(outfit: Outfit) -> frozenset[UUID]:
    return frozenset(outfit_item.item_id for outfit_item in outfit.items)


def _worn_at(outfit: Outfit) -> date | None:
    return outfit.feedback.worn_at if outfit.feedback else None


def _wearable(outfit: Outfit) -> bool:
    return bool(outfit.items) and not any(
        outfit_item.item.is_archived or outfit_item.item.needs_wash for outfit_item in outfit.items
    )


def _disliked(outfit: Outfit) -> bool:
    feedback = outfit.feedback
    return outfit.status in DECLINED or bool(
        feedback
        and (feedback.accepted is False or (feedback.rating is not None and feedback.rating <= 2))
    )


class TodayService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _query(self, user: User):
        return (
            select(Outfit)
            .where(Outfit.user_id == user.id)
            .options(
                selectinload(Outfit.items).selectinload(OutfitItem.item),
                selectinload(Outfit.feedback),
                selectinload(Outfit.family_ratings).selectinload(FamilyOutfitRating.user),
            )
        )

    async def worn_today(self, user: User, today: date) -> Outfit | None:
        result = await self.db.execute(
            self._query(user)
            .join(UserFeedback, UserFeedback.outfit_id == Outfit.id)
            .where(UserFeedback.worn_at == today)
            .order_by(Outfit.responded_at.desc().nulls_last(), Outfit.id)
            .limit(1)
        )
        return result.scalars().first()

    async def looks(
        self, user: User, feels_like: float | None = None
    ) -> tuple[date, Outfit | None, list[Outfit]]:
        today = get_user_today(user)
        result = await self.db.execute(
            self._query(user).where(
                and_(
                    Outfit.scheduled_for >= today - LOOK_BACK,
                    Outfit.scheduled_for <= today + LOOK_AHEAD,
                )
            )
        )
        outfits = list(result.scalars().all())

        # The same pieces can appear in several rows, so a dislike or a recent wear of one row
        # holds back all of them.
        blocked = {
            _item_ids(o)
            for o in outfits
            if _disliked(o) or ((worn := _worn_at(o)) and worn > today - REST)
        }

        def rank(outfit: Outfit) -> tuple:
            day = outfit.scheduled_for
            has_jacket = any(oi.item.type in OUTER_LAYERS for oi in outfit.items)
            wrong_for_weather = (
                feels_like is not None and (feels_like < JACKET_BELOW_C) != has_jacket
            )
            return (
                day != today,
                wrong_for_weather,
                day < today,
                abs((day - today).days),
                str(outfit.id),
            )

        looks: dict[frozenset[UUID], Outfit] = {}
        for outfit in sorted(outfits, key=rank):
            if _wearable(outfit) and _item_ids(outfit) not in blocked:
                looks.setdefault(_item_ids(outfit), outfit)
        return today, await self.worn_today(user, today), list(looks.values())[:MAX_LOOKS]

    async def wear(self, user: User, outfit_id: UUID) -> Outfit | None:
        """Record a look as worn today. Repeating the call returns the look already worn."""
        # Serializes a double tap, which would otherwise count every item twice.
        await self.db.execute(select(User.id).where(User.id == user.id).with_for_update())
        today = get_user_today(user)

        result = await self.db.execute(self._query(user).where(Outfit.id == outfit_id))
        outfit = result.scalar_one_or_none()
        if outfit is None:
            return None
        if worn := await self.worn_today(user, today):
            return worn

        if _worn_at(outfit) is not None or outfit.scheduled_for is None:
            outfit = await self._copy(outfit)
        elif outfit.scheduled_for > today:
            await self._give_day_to_todays_look(user, outfit, today)

        outfit.scheduled_for = today
        outfit.status = OutfitStatus.accepted
        outfit.responded_at = datetime.utcnow()
        feedback = outfit.feedback
        if feedback is None:
            feedback = UserFeedback(outfit_id=outfit.id)
            outfit.feedback = feedback
        feedback.accepted = True
        feedback.worn_at = today
        await ItemService(self.db).record_wears(
            user.id,
            [outfit_item.item_id for outfit_item in outfit.items],
            today,
            occasion=outfit.occasion,
            outfit_id=outfit.id,
        )
        await self.db.flush()
        return outfit

    async def _copy(self, source: Outfit) -> Outfit:
        copy = Outfit(
            user_id=source.user_id,
            occasion=source.occasion,
            source=OutfitSource.manual,
            status=OutfitStatus.pending,
            cloned_from_outfit_id=source.id,
            name=source.name,
            reasoning=source.reasoning,
            style_notes=source.style_notes,
        )
        self.db.add(copy)
        await self.db.flush()
        self.db.add_all(
            OutfitItem(
                outfit_id=copy.id,
                item_id=outfit_item.item_id,
                position=outfit_item.position,
                layer_type=outfit_item.layer_type,
            )
            for outfit_item in source.items
        )
        await self.db.flush()
        return await load_full_outfit(self.db, copy.id)

    async def _give_day_to_todays_look(self, user: User, chosen: Outfit, today: date) -> None:
        result = await self.db.execute(
            select(Outfit)
            .outerjoin(UserFeedback, UserFeedback.outfit_id == Outfit.id)
            .where(
                Outfit.user_id == user.id,
                Outfit.scheduled_for == today,
                Outfit.status.not_in(DECLINED),
                or_(UserFeedback.id.is_(None), UserFeedback.worn_at.is_(None)),
            )
            .order_by(Outfit.created_at, Outfit.id)
            .limit(1)
        )
        if planned := result.scalars().first():
            planned.scheduled_for = chosen.scheduled_for
