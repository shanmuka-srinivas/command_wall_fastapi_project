from datetime import datetime
from fastapi import HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection


async def update_configuration(
    access_token: str,
    refresh_token: str,
    collection: AsyncIOMotorCollection,
    source_id: str,
):
    """
    Update the access_token and refresh_token inside the tenant_data_sources collection
    for the given datasource_name.
    """

    # --- Step 1: Find the tenant datasource record ---
    tenant_datasource = await collection.find_one({"source_id": source_id})

    if not tenant_datasource:
        raise HTTPException(
            status_code=404,
            detail=f"TenantDataSource for {source_id} not found"
        )

    # --- Step 2: Prepare updated configuration ---
    existing_config = tenant_datasource.get("configuration", {}) or {}
    updated_config = dict(existing_config)  # make a copy

    updated_config["access_token"] = access_token
    updated_config["refresh_token"] = refresh_token

    # --- Step 3: Perform the MongoDB update ---
    result = await collection.update_one(
        {"_id": tenant_datasource["_id"]},
        {
            "$set": {
                "configuration": updated_config,
                "updated_at": datetime.utcnow()
            }
        }
    )

    if result.modified_count == 0:
        raise HTTPException(status_code=500, detail="Failed to update configuration")

    # --- Step 4: Fetch updated document and return ---
    updated_doc = await collection.find_one({"_id": tenant_datasource["_id"]})

    return {
        "status": "success",
        "configuration": updated_doc.get("configuration")
    }
