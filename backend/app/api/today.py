from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.outfits import OutfitResponse, _run_learning_safely, outfit_to_response
from app.database import DbSession
from app.models.user import User
from app.services.studio_service import load_full_outfit
from app.services.suggestion_cache import clear_suggestions
from app.services.today_service import TodayService
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException

router = APIRouter(prefix="/today", tags=["Today"])

CurrentUser = Annotated[User, Depends(get_current_user)]


class TodayResponse(BaseModel):
    date: date
    worn: OutfitResponse | None
    looks: list[OutfitResponse]


@router.get("", response_model=TodayResponse)
async def get_today(
    db: DbSession,
    current_user: CurrentUser,
    feels_like: Annotated[float | None, Query(ge=-90, le=70, description="Celsius")] = None,
) -> TodayResponse:
    today, worn, looks = await TodayService(db).looks(current_user, feels_like)
    return TodayResponse(
        date=today,
        worn=outfit_to_response(worn) if worn else None,
        looks=[outfit_to_response(look) for look in looks],
    )


@router.post("/{outfit_id}/wear", response_model=OutfitResponse)
async def wear_today(outfit_id: UUID, db: DbSession, current_user: CurrentUser) -> OutfitResponse:
    outfit = await TodayService(db).wear(current_user, outfit_id)
    if outfit is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "OUTFIT_NOT_FOUND", "Outfit not found")
    worn_id, occasion = outfit.id, outfit.occasion
    await db.commit()
    await _run_learning_safely(db, worn_id, current_user.id)
    await clear_suggestions(current_user.id, occasion)
    return outfit_to_response(await load_full_outfit(db, worn_id))
