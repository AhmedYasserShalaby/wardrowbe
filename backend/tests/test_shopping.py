from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.api.auth import create_access_token
from app.models import ClothingItem, User
from tests.identity_helpers import add_users_with_identities

URL = "/api/v1/shopping"


def option(**overrides) -> dict:
    return {
        "source_id": str(uuid4()),
        "gap": "Knit polo",
        "rank": 1,
        "name": "Test polo",
        "brand": "Example",
        "type": "polo",
        "primary_color": "navy",
        "size": "S",
        "material": "cotton",
        "composition": "100% cotton",
        "price": "40.00",
        "url": "https://example.com/polo",
        "checked_on": "2026-01-02",
        **overrides,
    }


def shopping_list(*items: dict) -> dict:
    return {"budget": {"amount": "100.00", "currency": "EUR"}, "items": list(items)}


async def put(client: AsyncClient, headers: dict, *items: dict):
    return await client.put(URL, json=shopping_list(*items), headers=headers)


async def count_items(db, user_id) -> int:
    return await db.scalar(
        select(func.count()).select_from(ClothingItem).where(ClothingItem.user_id == user_id)
    )


@pytest.mark.asyncio
async def test_empty_list(client, test_user, auth_headers):
    response = await client.get(URL, headers=auth_headers)
    assert response.json() == {"budget": None, "spent": 0, "currency": "EUR", "items": []}


@pytest.mark.asyncio
async def test_three_options_per_gap_at_most(client, test_user, auth_headers):
    three = [option(rank=rank) for rank in (1, 2, 3)]
    assert len((await put(client, auth_headers, *three)).json()["items"]) == 3
    assert (await put(client, auth_headers, option(rank=4))).status_code == 422
    assert (await put(client, auth_headers, *three, option(rank=3))).status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad", [{"url": "javascript:alert(1)"}, {"type": "spaceship"}, {"price": "-1"}]
)
async def test_rejects_bad_options(client, test_user, auth_headers, bad):
    assert (await put(client, auth_headers, option(**bad))).status_code == 422


@pytest.mark.asyncio
async def test_keeps_gap_order_and_ranks_options(client, test_user, auth_headers):
    items = [option(gap="Shoes", rank=2), option(gap="Belt"), option(gap="Shoes", rank=1)]
    listed = (await put(client, auth_headers, *items)).json()["items"]
    assert [(i["gap"], i["rank"]) for i in listed] == [("Shoes", 1), ("Shoes", 2), ("Belt", 1)]


@pytest.mark.asyncio
async def test_open_options_are_not_owned(client, test_user, auth_headers, db_session):
    await put(client, auth_headers, option())
    assert await count_items(db_session, test_user.id) == 0


@pytest.mark.asyncio
async def test_buy_creates_one_owned_item(client, test_user, auth_headers, db_session):
    wanted = option()
    listed = (await put(client, auth_headers, wanted)).json()["items"][0]
    url = f"{URL}/{listed['id']}/buy"

    bought = await client.post(url, json={"price": "35.50", "size": "M"}, headers=auth_headers)
    assert bought.status_code == 201
    item = await db_session.get(ClothingItem, bought.json()["item_id"])
    assert (item.name, item.type, item.primary_color) == ("Test polo", "polo", "navy")
    assert (float(item.purchase_price), item.tags["size"]) == (35.5, "M")
    assert item.material == "cotton"

    again = await client.post(url, json={}, headers=auth_headers)
    assert again.status_code == 404

    # Sending the same list again must not reopen or duplicate a bought piece.
    after = (await put(client, auth_headers, wanted)).json()
    assert (after["items"], after["spent"], after["budget"]) == ([], 35.5, 100)
    assert await count_items(db_session, test_user.id) == 1


@pytest.mark.asyncio
async def test_buying_closes_only_its_gap(client, test_user, auth_headers):
    items = [option(), option(rank=2), option(gap="Belt", type="belt")]
    listed = (await put(client, auth_headers, *items)).json()["items"]
    await client.post(f"{URL}/{listed[0]['id']}/buy", json={}, headers=auth_headers)
    left = (await client.get(URL, headers=auth_headers)).json()["items"]
    assert [item["gap"] for item in left] == ["Belt"]


@pytest.mark.asyncio
async def test_pairs_with_lists_owned_pieces_only(client, test_user, auth_headers, db_session):
    jeans, archived = uuid4(), uuid4()
    for source_id, name, is_archived in ((jeans, "Jeans", False), (archived, "Old", True)):
        db_session.add(
            ClothingItem(
                user_id=test_user.id,
                type="jeans",
                name=name,
                upload_key=f"inventory:{source_id}",
                is_archived=is_archived,
            )
        )
    await db_session.commit()
    pairs = [str(jeans), str(archived), str(uuid4())]
    listed = (await put(client, auth_headers, option(pairs_with=pairs))).json()["items"][0]
    assert [pair["name"] for pair in listed["pairs_with"]] == ["Jeans"]


@pytest.mark.asyncio
async def test_lists_are_private(client, test_user, auth_headers, db_session):
    listed = (await put(client, auth_headers, option())).json()["items"][0]
    other = User(
        id=uuid4(),
        external_id=f"other-{uuid4()}",
        email=f"other-{uuid4()}@example.com",
        display_name="Other",
        timezone="UTC",
        is_active=True,
        email_verified=True,
    )
    (identity,) = await add_users_with_identities(db_session, other)
    await db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(other.id, identity.id)}"}

    assert (await client.get(URL, headers=headers)).json()["items"] == []
    stolen = await client.post(f"{URL}/{listed['id']}/buy", json={}, headers=headers)
    assert stolen.status_code == 404
    await put(client, headers)
    assert len((await client.get(URL, headers=auth_headers)).json()["items"]) == 1
