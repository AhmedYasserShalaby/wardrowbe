# Import an owned wardrobe

Run the importer from `backend/` against a migrated PostgreSQL database. Use the UUID of an existing account in that database. The command uses the app's `DATABASE_URL` and Python environment.

```sh
python -m alembic upgrade head
python -m scripts.import_inventory --user-id <account-uuid> --file /absolute/private/path/owned.json
```

Use an untracked file with a version number and an array of items. This example contains synthetic data.

```json
{
  "version": 1,
  "items": [
    {
      "source_id": "c8c6aede-7c35-4489-bc0c-f5a9d38745c7",
      "ownership_status": "owned",
      "name": "Rust corduroy overshirt",
      "type": "shirt",
      "subtype": null,
      "brand": null,
      "primary_color": "orange",
      "colors": ["orange"],
      "purchase_price": null,
      "purchase_date": null,
      "tags": { "size": null, "fit": "regular" }
    }
  ]
}
```

Give each physical item its own `source_id` and keep that UUID in later runs. The importer validates the file before writing and skips IDs already imported to the account. Edits, photos, and usage records remain in the app. Update items with the wardrobe editor. Archive retired items to keep their history; remove a deleted item from the import file to retire its source record too.

Records are available immediately with manual tags and no primary image. Open an item to add its first photo. This workflow uses the existing photo attachment flow, and photo analysis becomes available once there is an image. A downgrade stores an empty path for items without a photo. Upgrading restores it to null.

Store wishlist and ordered items separately. Keep the real inventory, profile, photos, and credentials in local private storage and use synthetic fixtures for shared tests.
