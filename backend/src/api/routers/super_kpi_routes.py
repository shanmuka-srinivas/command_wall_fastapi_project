from datetime import datetime, timezone
from typing import List
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status, Body
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from motor.motor_asyncio import AsyncIOMotorDatabase
from src.core.database import get_db
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.super_kpi import SuperKPI, SuperKPICreate, SuperKPIsResponseData, SuperKPIUpdate
from src.schemas.collection_deps import get_kpi_collection, get_audit_logs_collection
from src.utils.utils import create_audit_log_model, extract_changes, ChangeDetail

router = APIRouter()


@router.post("/", response_model=BaseResponse[SuperKPI], status_code=status.HTTP_201_CREATED)
async def create_kpi(
        kpi: SuperKPICreate,
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Create a new Key Performance Indicator (SuperKPI) Template."""
    try:
        kpi_document = SuperKPI(**kpi.model_dump())
        kpi_dict = kpi_document.model_dump(by_alias=True, exclude=["id"])

        result = await collection.insert_one(kpi_dict)
        created_kpi = await collection.find_one({"_id": result.inserted_id})
        if created_kpi is None:
            raise HTTPException(status_code=500, detail="Failed to create and retrieve SuperKPI.")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created Super KPI: {kpi.name}",
            changes=[ChangeDetail(field=kpi.name, new_value=f"New Super KPI: {kpi.name}")],
            tenant_id=0,  # Super KPIs are not tenant-specific
            affected_entity="Super KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="SuperKPI created successfully.", data=SuperKPI(**created_kpi))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.get("/", response_model=BaseResponse[SuperKPIsResponseData])
async def read_kpis_data(
        page: int = 1,
        page_size: int = 10,
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a list of SuperKPIs with pagination using page and page_size."""
    try:
        skip = (page - 1) * page_size
        limit = page_size
        kpis = await collection.find().skip(skip).limit(limit).to_list(length=limit)
        kpis_response_data = SuperKPIsResponseData(
            kpis=[SuperKPI(**kpi) for kpi in kpis],
            total_entries=await collection.count_documents({})
        )
        return BaseResponse(
            status=True,
            message="SuperKPIs retrieved successfully.",
            data=kpis_response_data
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.post("/bulk_upload", response_model=BaseResponse[List[SuperKPI]], status_code=status.HTTP_201_CREATED)
async def create_multiple_kpis(
        kpis: List[SuperKPICreate],
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Create multiple SuperKPIs at once."""
    try:
        kpi_documents = [SuperKPI(**kpi.model_dump()).model_dump(by_alias=True, exclude=["id"]) for kpi in kpis]

        if not kpi_documents:
            raise HTTPException(status_code=400, detail="No KPI data provided")

        result = await collection.insert_many(kpi_documents)
        created_kpis = await collection.find({"_id": {"$in": result.inserted_ids}}).to_list(
            length=len(result.inserted_ids))

        kpi_names = ", ".join([kpi.name for kpi in kpis])
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Bulk uploaded Super KPIs",
            changes=[ChangeDetail(field="kpi_names", new_value="New Bulk Super KPIs")],
            tenant_id=0,
            affected_entity="Super KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message=f"{len(created_kpis)} SuperKPIs created successfully.",
            data=[SuperKPI(**kpi) for kpi in created_kpis]
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.get("/{kpi_id}", response_model=BaseResponse[SuperKPI], status_code=200)
async def read_kpi(
        kpi_id: PyObjectId,
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a single SuperKPI by its ID."""
    try:
        kpi = await collection.find_one({"_id": kpi_id})
        if kpi is None:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message=f"SuperKPI with id {kpi_id} not found",
                data=None
            )

        return BaseResponse(status=True, message="SuperKPI retrieved successfully.", data=SuperKPI(**kpi))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.put("/{kpi_id}", response_model=BaseResponse[SuperKPI])
async def update_kpi(
        kpi_id: PyObjectId,
        kpi_update: SuperKPIUpdate,
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Update a SuperKPI's base template details and/or its base configuration."""
    try:
        existing_kpi = await collection.find_one({"_id": kpi_id})
        if existing_kpi is None:
            raise HTTPException(status_code=404, detail=f"SuperKPI with id {kpi_id} not found")

        update_data = kpi_update.model_dump(exclude_unset=True)
        if not update_data:
            raise HTTPException(status_code=400, detail="No update data provided")
        update_data["updated_at"] = datetime.now(tz=timezone.utc)

        updated_kpi = await collection.find_one_and_update(
            {"_id": kpi_id}, {"$set": update_data}, return_document=ReturnDocument.AFTER
        )
        if updated_kpi is None:
            raise HTTPException(status_code=404, detail=f"SuperKPI with id {kpi_id} not found")

        description, change_details = extract_changes(existing_kpi, update_data, updated_kpi["name"])
        if description:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="Update",
                description=description,
                changes=change_details,
                tenant_id=0,
                affected_entity="Super KPI",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="SuperKPI updated successfully.", data=SuperKPI(**updated_kpi))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.delete("/{kpi_id}", response_model=BaseResponse)
async def delete_kpi(
        kpi_id: PyObjectId,
        collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Delete a SuperKPI template and all its associated overrides."""
    try:
        kpi_to_delete = await collection.find_one({"_id": kpi_id})
        if kpi_to_delete is None:
            raise HTTPException(status_code=404, detail=f"SuperKPI with id {kpi_id} not found")

        result = await collection.delete_one({"_id": kpi_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail=f"SuperKPI with id {kpi_id} not found")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted Super KPI: {kpi_to_delete['name']}",
            changes=[ChangeDetail(field=kpi_to_delete['name'], previous_value=f"Has {kpi_to_delete['name']}", new_value=f"{kpi_to_delete['name']} Removed")],
            tenant_id=0,
            affected_entity="Super KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message=f"SuperKPI {kpi_id} deleted successfully.", data=None)
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

# @router.delete("/collections/drop", response_model=dict)
# async def drop_collections(
#     collections: List[str] = Body(..., embed=True),
# ):
#     """
#     Drop one or more MongoDB collections.
#
#     Example body:
#     {
#         "collections": ["kpis", "audit_logs"]
#     }
#     """
#     db = get_db()
#     existing_collections = await db.list_collection_names()
#
#     dropped = []
#     not_found = []
#
#     for col_name in collections:
#         if col_name in existing_collections:
#             await db.drop_collection(col_name)
#             dropped.append(col_name)
#         else:
#             not_found.append(col_name)
#
#     if not dropped:
#         raise HTTPException(status_code=404, detail="No matching collections found to drop.")
#
#     return {
#         "status": True,
#         "message": f"Dropped collections: {dropped}",
#         "not_found": not_found or None
#     }

# @router.post("/migrate-add-image-url-to-client-kpi-packs",
#              status_code=status.HTTP_200_OK,
#              summary="Add image_url field to ClientKPIPack documents",
#              description="This endpoint migrates existing ClientKPIPack documents to add the image_url field")
# async def migrate_add_image_url_to_client_kpi_packs(db: AsyncIOMotorDatabase = Depends(get_db)):
#     """
#     Migration endpoint to add the 'image_url' field to existing ClientKPIPack documents.
#     This endpoint migrates existing ClientKPIPack documents in the client_kpis collection
#     to include the 'image_url' field by looking up the value from the corresponding KPI Pack.
#     """
#     try:
#         print("Starting migration: Adding image_url field to ClientKPIPack documents...")
#
#         client_kpis_collection = db["client_kpis"]
#
#         total_docs = await client_kpis_collection.count_documents({"kpi_packs": {"$exists": True, "$ne": []}})
#         print(f"Found {total_docs} client documents with kpi_packs to process")
#
#         processed_count = 0
#         updated_count = 0
#
#         async for client_doc in client_kpis_collection.find({"kpi_packs": {"$exists": True, "$ne": []}}):
#             updated_packs = []
#             needs_update = False
#
#             for pack in client_doc.get("kpi_packs", []):
#                 kpi_pack_id = pack.get("kpi_pack_id")
#                 if not kpi_pack_id:
#                     updated_packs.append(pack)
#                     continue
#
#                 # Convert to ObjectId safely
#                 if isinstance(kpi_pack_id, str):
#                     try:
#                         kpi_pack_id = ObjectId(kpi_pack_id)
#                     except Exception:
#                         updated_packs.append(pack)
#                         continue
#
#                 original_pack = await db["kpi_packs"].find_one({"_id": kpi_pack_id})
#
#                 if "image_url" not in pack or pack.get("image_url") == "":
#                     if original_pack and "image_url" in original_pack:
#                         pack["image_url"] = original_pack.get("image_url")
#                     else:
#                         pack["image_url"] = ""  # default if not found
#                     needs_update = True
#
#                 updated_packs.append(pack)  # always append to preserve all packs
#
#             if needs_update:
#                 result = await client_kpis_collection.update_one(
#                     {"_id": client_doc["_id"]},
#                     {"$set": {"kpi_packs": updated_packs}}
#                 )
#
#                 if result.modified_count > 0:
#                     updated_count += 1
#                     print(f"Updated client document with _id: {client_doc['_id']}")
#
#             processed_count += 1
#
#         print(f"Migration completed. Processed {processed_count} documents, updated {updated_count} documents.")
#
#         return BaseResponse(
#             status=True,
#             message=f"Migration completed successfully. Processed {processed_count} documents, updated {updated_count} documents.",
#             data={
#                 "total_processed": processed_count,
#                 "total_updated": updated_count
#             }
#         )
#
#     except Exception as e:
#         print(f"Error during migration: {str(e)}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Migration failed: {str(e)}"
#         )