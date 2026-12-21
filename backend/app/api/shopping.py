from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.database import DbSession
from app.models.user import User
from app.schemas.shopping import BuyRequest, BuyResponse, ShoppingListIn, ShoppingListOut
from app.services.shopping_service import ShoppingService
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException

router = APIRouter(prefix="/shopping", tags=["Shopping"])

CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("", response_model=ShoppingListOut)
async def get_shopping_list(db: DbSession, current_user: CurrentUser) -> ShoppingListOut:
    return await ShoppingService(db).get_list(current_user.id)


@router.put("", response_model=ShoppingListOut)
async def replace_shopping_list(
    data: ShoppingListIn, db: DbSession, current_user: CurrentUser
) -> ShoppingListOut:
    service = ShoppingService(db)
    await service.replace_open(current_user.id, data)
    return await service.get_list(current_user.id)


@router.post("/{shopping_id}/buy", response_model=BuyResponse, status_code=status.HTTP_201_CREATED)
async def buy_shopping_item(
    shopping_id: UUID, data: BuyRequest, db: DbSession, current_user: CurrentUser
) -> BuyResponse:
    item = await ShoppingService(db).buy(current_user, shopping_id, data)
    if item is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")
    return BuyResponse(item_id=item.id)
