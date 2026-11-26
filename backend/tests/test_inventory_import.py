import asyncio
from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import func, select

from app.models import ClothingItem
from scripts.import_inventory import Inventory, import_owned_items


def synthetic_item(**changes):
    return {
        "source_id": uuid4(),
        "ownership_status": "owned",
        "name": "Red training top",
        "type": "shirt",
        "primary_color": "red",
        "tags": {"fit": "regular", "formality": "casual"},
        **changes,
    }


def test_rejects_wishlist_and_repeated_keys():
    item = synthetic_item()
    with pytest.raises(ValidationError, match="different source_id"):
        Inventory.model_validate({"version": 1, "items": [item, item]})
    with pytest.raises(ValidationError, match="ownership_status"):
        Inventory.model_validate(
            {"version": 1, "items": [synthetic_item(ownership_status="wishlist")]}
        )


async def test_import_preserves_edits_and_distinct_matching_items(
    client, test_user, auth_headers, db_session
):
    inventory = Inventory.model_validate(
        {"version": 1, "items": [synthetic_item(), synthetic_item()]}
    )
    assert await import_owned_items(db_session, test_user.id, inventory) == 2
    await db_session.commit()

    response = await client.get("/api/v1/items", headers=auth_headers)
    assert response.status_code == 200
    records = response.json()["items"]
    assert len(records) == 2
    assert len({item["id"] for item in records}) == 2
    for item in records:
        assert item["image_path"] is None
        assert item["image_url"] is None
        assert item["status"] == "ready"
        assert item["tagged_by"] == "manual"
        assert item["colors"] == item["tags"]["colors"] == ["red"]
        assert item["formality"] == item["tags"]["formality"] == "casual"
        assert item["tags"]["fit"] == "regular"

    item_id = records[0]["id"]
    updated = await client.patch(
        f"/api/v1/items/{item_id}", headers=auth_headers, json={"name": "Altered training top"}
    )
    assert updated.status_code == 200
    await db_session.commit()

    assert await import_owned_items(db_session, test_user.id, inventory) == 0
    await db_session.commit()
    updated = await client.get(f"/api/v1/items/{item_id}", headers=auth_headers)
    assert updated.json()["name"] == "Altered training top"

    no_photo = await client.post(f"/api/v1/items/{item_id}/analyze", headers=auth_headers)
    assert no_photo.status_code == 400
    assert no_photo.json()["error_code"] == "ITEM_HAS_NO_IMAGE"

    image = BytesIO()
    Image.new("RGB", (32, 32), (180, 70, 40)).save(image, format="PNG")
    attached = await client.put(
        f"/api/v1/items/{item_id}/image",
        headers=auth_headers,
        files={"image": ("swatch.png", image.getvalue(), "image/png")},
    )
    assert attached.status_code == 200
    assert attached.json()["image_url"].startswith("/api/v1/images/")
    assert attached.json()["name"] == "Altered training top"


async def test_concurrent_imports_create_one_row(test_user, session_maker):
    inventory = Inventory.model_validate({"version": 1, "items": [synthetic_item()]})

    async def run_batch():
        async with session_maker.begin() as db:
            return await import_owned_items(db, test_user.id, inventory)

    assert sorted(await asyncio.gather(run_batch(), run_batch())) == [0, 1]
    async with session_maker() as db:
        total = await db.scalar(
            select(func.count())
            .select_from(ClothingItem)
            .where(ClothingItem.user_id == test_user.id)
        )
        assert total == 1
