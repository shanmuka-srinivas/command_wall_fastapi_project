def upgrade(db):
    """
    Renames the 'client_id' field to 'tenant_id' in all relevant collections.
    """
    print("Applying migration v002: Renaming 'client_id' to 'tenant_id'...")

    # Collections that need the 'client_id' field renamed.
    # This list is based on the top-level Pydantic models you provided
    # that map directly to MongoDB collections with a 'client_id' field.
    collections = db.list_collection_names()

    for collection_name in collections:
            print(f"Updating collection: {collection_name}")
            db[collection_name].update_many(
                {"client_id": {"$exists": True}},
                {"$rename": {"client_id": "tenant_id"}}
            )

    print("Migration v002 completed successfully.")

def downgrade(db):
    """
    Reverts the field name from 'tenant_id' back to 'client_id'.
    """
    print("Rolling back migration v002: Renaming 'tenant_id' to 'client_id'...")

    # Collections to revert
    collections_to_revert = [
        "clientlinkedkpis",
        "kpitemplates",
        "clientkpilinks",
    ]

    for collection_name in collections_to_revert:
        print(f"Reverting collection: {collection_name}")
        db[collection_name].update_many(
            {"tenant_id": {"$exists": True}},
            {"$rename": {"tenant_id": "client_id"}}
        )

    print("Rollback v002 completed successfully.")