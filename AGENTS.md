# Wardrobe development

Use Wardrowbe's database as the source of current ownership. For personal recommendations or shopping decisions, consult the private profile at `WARDROBE_PROFILE_PATH` or `../.private/WARDROBE_PROFILE.md` when available. Use synthetic data in cloud work and public code.

Keep wishlist and ordered items out of the owned inventory. Keep archived and sold or donated items out of active outfit suggestions. Leave unknown item attributes unset, and distinguish proposed purchases from complete outfits using owned pieces.

Store wardrobe profiles, inventory imports, shopping lists, photos, database exports, and credentials in private local storage. Push only application code and sanitized test data to the personal fork. Keep the original upstream fetch-only.

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for normal development and the [inventory import guide](docs/inventory-import.md) for repeatable local imports.
