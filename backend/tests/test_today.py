from datetime import timedelta
from uuid import uuid4

import pytest

from app.api.auth import create_access_token
from app.models import ClothingItem, User
from app.models.outfit import Outfit, OutfitItem, OutfitSource, OutfitStatus, UserFeedback
from app.utils.timezone import get_user_today
from tests.identity_helpers import add_users_with_identities

URL = "/api/v1/today"


async def add_item(db, user, type_="sweatshirt", **fields) -> ClothingItem:
    item = ClothingItem(
        id=uuid4(), user_id=user.id, type=type_, name=type_, status="ready", tags={}, **fields
    )
    db.add(item)
    await db.flush()
    return item


async def add_look(db, user, days=0, items=None, worn=None, rating=None, **fields) -> Outfit:
    today = get_user_today(user)
    items = items or [await add_item(db, user), await add_item(db, user, "jeans")]
    look = Outfit(
        id=uuid4(),
        user_id=user.id,
        occasion="casual",
        scheduled_for=today + timedelta(days=days),
        source=OutfitSource.external,
        **{"status": OutfitStatus.pending, **fields},
    )
    db.add(look)
    await db.flush()
    db.add_all(OutfitItem(outfit_id=look.id, item_id=i.id, position=n) for n, i in enumerate(items))
    if worn is not None or rating is not None:
        worn_at = None if worn is None else today - timedelta(days=worn)
        db.add(UserFeedback(outfit_id=look.id, accepted=True, worn_at=worn_at, rating=rating))
    await db.commit()
    return look


async def offered(client, headers, **params) -> list[str]:
    response = await client.get(URL, params=params, headers=headers)
    assert response.status_code == 200, response.text
    return [look["id"] for look in response.json()["looks"]]


async def wear(client, headers, look_id):
    return await client.post(f"{URL}/{look_id}/wear", headers=headers)


@pytest.mark.asyncio
async def test_todays_look_comes_first_then_upcoming_then_past(
    client, db_session, test_user, auth_headers
):
    ids = {}
    for days in (-1, 2, 0, 1):
        ids[days] = str((await add_look(db_session, test_user, days)).id)
    assert await offered(client, auth_headers) == [ids[0], ids[1], ids[2], ids[-1]]


@pytest.mark.asyncio
async def test_cold_weather_prefers_looks_with_a_jacket(
    client, db_session, test_user, auth_headers
):
    light = await add_look(db_session, test_user, 1)
    items = [await add_item(db_session, test_user, t) for t in ("polo", "jeans", "jacket")]
    warm = await add_look(db_session, test_user, 2, items)
    assert await offered(client, auth_headers, feels_like=4) == [str(warm.id), str(light.id)]
    assert await offered(client, auth_headers, feels_like=24) == [str(light.id), str(warm.id)]


@pytest.mark.asyncio
async def test_unwearable_looks_are_left_out(client, db_session, test_user, auth_headers):
    jeans = await add_item(db_session, test_user, "jeans")
    dirty = await add_item(db_session, test_user, needs_wash=True)
    gone = await add_item(db_session, test_user, is_archived=True)
    liked = await add_item(db_session, test_user)
    await add_look(db_session, test_user, 0, [dirty, jeans])
    await add_look(db_session, test_user, 0, [gone, jeans])
    await add_look(db_session, test_user, 1, status=OutfitStatus.rejected)
    await add_look(db_session, test_user, -9, worn=9, rating=1)
    # Rejecting one row also hides another row with the same pieces.
    await add_look(db_session, test_user, 1, [liked, jeans], status=OutfitStatus.rejected)
    await add_look(db_session, test_user, 2, [liked, jeans])
    assert await offered(client, auth_headers) == []


@pytest.mark.asyncio
async def test_a_worn_look_rests_then_returns(client, db_session, test_user, auth_headers):
    await add_look(db_session, test_user, -1, worn=1)
    rested = await add_look(db_session, test_user, -5, worn=5)
    assert await offered(client, auth_headers) == [str(rested.id)]


@pytest.mark.asyncio
async def test_wearing_counts_once(client, db_session, test_user, auth_headers):
    look = await add_look(db_session, test_user)
    first = await wear(client, auth_headers, look.id)
    again = await wear(client, auth_headers, look.id)
    assert first.status_code == again.status_code == 200
    assert first.json()["id"] == again.json()["id"] == str(look.id)
    assert first.json()["status"] == "accepted"

    full = (await client.get(URL, headers=auth_headers)).json()
    assert full["worn"]["id"] == str(look.id)
    assert full["looks"] == []
    for piece in full["worn"]["items"]:
        item = await client.get(f"/api/v1/items/{piece['id']}", headers=auth_headers)
        assert item.json()["wear_count"] == 1


@pytest.mark.asyncio
async def test_wearing_a_later_look_swaps_the_days(client, db_session, test_user, auth_headers):
    today = get_user_today(test_user)
    planned = await add_look(db_session, test_user, 0)
    later = await add_look(db_session, test_user, 3)
    planned_id, later_id = planned.id, later.id
    assert (await wear(client, auth_headers, later_id)).json()["scheduled_for"] == str(today)
    moved = await db_session.get(Outfit, planned_id, populate_existing=True)
    assert moved.scheduled_for == today + timedelta(days=3)


@pytest.mark.asyncio
async def test_wearing_a_past_look_again_keeps_its_history(
    client, db_session, test_user, auth_headers
):
    today = get_user_today(test_user)
    old = await add_look(db_session, test_user, -6, worn=6)
    old_id = old.id
    worn = (await wear(client, auth_headers, old_id)).json()
    assert worn["id"] != str(old_id)
    assert worn["cloned_from_outfit_id"] == str(old_id)
    assert worn["feedback"]["worn_at"] == str(today)
    assert len(worn["items"]) == 2
    kept = await client.get(f"/api/v1/outfits/{old_id}", headers=auth_headers)
    assert kept.json()["feedback"]["worn_at"] == str(today - timedelta(days=6))


@pytest.mark.asyncio
async def test_other_accounts_cannot_see_or_wear_a_look(
    client, db_session, test_user, auth_headers
):
    look = await add_look(db_session, test_user)
    other = User(
        id=uuid4(),
        external_id=f"other-{uuid4()}",
        email=f"{uuid4()}@example.com",
        display_name="Other",
        is_active=True,
    )
    [identity] = await add_users_with_identities(db_session, other)
    await db_session.commit()
    headers = {"Authorization": f"Bearer {create_access_token(other.id, identity.id)}"}
    assert await offered(client, headers) == []
    assert (await wear(client, headers, look.id)).status_code == 404
