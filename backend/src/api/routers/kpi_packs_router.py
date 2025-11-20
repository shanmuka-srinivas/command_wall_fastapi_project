from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo import ReturnDocument
from pymongo.errors import PyMongoError
from src.core.middleware.logging import logger
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.kpi_packs import KPIPack, KPIPackCreate, KPIPackUpdate
from src.models.super_kpi import SuperKPIImport
from src.schemas.collection_deps import get_kpi_pack_collection, get_kpi_collection, get_client_kpis_collection, get_audit_logs_collection
from src.utils.utils import create_audit_log_model, extract_changes, ChangeDetail

router = APIRouter()

@router.post("/", response_model=BaseResponse[KPIPack], status_code=status.HTTP_201_CREATED)
async def create_kpi_pack(
    kpi_pack: KPIPackCreate,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Create a new KPI Pack."""
    try:
        now = datetime.now(timezone.utc)
        kpi_pack_document = KPIPack(**kpi_pack.model_dump(), created_at=now, updated_at=now)
        kpi_pack_dict = kpi_pack_document.model_dump(by_alias=True, exclude=["id"])
        result = await collection.insert_one(kpi_pack_dict)
        created_kpi_pack = await collection.find_one({"_id": result.inserted_id})
        if created_kpi_pack is None:
            raise HTTPException(status_code=500, detail="Failed to create and retrieve KPI Pack.")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created KPI Pack: {kpi_pack.name}",
            changes=[ChangeDetail(field=kpi_pack.name, new_value=f"New KPI Pack: {kpi_pack.name}")],
            tenant_id=0,  # KPI Packs are not tenant-specific
            affected_entity="KPI Pack",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="KPI Pack created successfully.", data=KPIPack(**created_kpi_pack))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.get("/", response_model=BaseResponse[list[KPIPack]])
async def read_kpi_packs(
        client_id: int = 0,
        sector: Optional[List[str]] =  Query(None),
    client_pack_id: int = 0,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    kpi_collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
    client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a list of KPI Packs."""
    try:
        client_pack_id = client_pack_id + 1
        imported_kpi_ids_dict = {}
        if client_id > 0:
            client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
            if client_kpis_doc:
                for pack in client_kpis_doc.get("kpi_packs", []):
                    for kpi in pack.get("linked_kpis", []):
                        if "super_kpi_id" in kpi and kpi["super_kpi_id"]:
                            sector_val = kpi["sector"]
                            super_kpi_id = kpi["super_kpi_id"]
                            if sector_val not in imported_kpi_ids_dict:
                                imported_kpi_ids_dict[sector_val] = [super_kpi_id]
                            else:
                                imported_kpi_ids_dict[sector_val].append(super_kpi_id)
        kpi_packs = []
        if sector is not None:
            for kk in sector:
                kpi_packs.extend(await collection.find({'sector' : kk}).to_list(length=None))
        else:
            kpi_packs = await collection.find({}).to_list(length=None)
        packs_with_counts = []
        for kpi_pack in kpi_packs:
            filter_query = {}
            if kpi_pack.get("sector") is not None:
                filter_query["sector"] = str(kpi_pack["sector"])
            if client_pack_id and client_pack_id >= 0:
                filter_query["client_pack_id"] = {"$lte": client_pack_id}
            kpis = await kpi_collection.find(filter_query).to_list(length=None)
            kpi_ids = [kpi["_id"] for kpi in kpis]
            kpi_pack["kpi_ids"] = kpi_ids
            if client_id > 0:
                kpi_pack["imported_kpi_ids"] = imported_kpi_ids_dict[kpi_pack.get("sector")] if kpi_pack.get("sector") in imported_kpi_ids_dict else []
            packs_with_counts.append(KPIPack(**kpi_pack))
        return BaseResponse(
            status=True,
            message="KPI Packs retrieved successfully.",
            data=packs_with_counts
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}")

@router.get("/{kpi_pack_id}", response_model=BaseResponse[KPIPack], status_code=200)
async def read_kpi_pack(
    kpi_pack_id: PyObjectId,
    client_id: int = 0,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    kpi_collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
    client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a single KPI Pack by its ID."""
    try:
        kpi_pack = await collection.find_one({"_id": kpi_pack_id})
        if kpi_pack is None:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message=f"KPI Pack with id {kpi_pack_id} not found",
                data=None
            )

        imported_kpi_ids: list[PyObjectId] = []
        if client_id > 0:
            client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
            if client_kpis_doc:
                for pack in client_kpis_doc.get("kpi_packs", []):
                    if pack.get("kpi_pack_id") == kpi_pack_id:
                        imported_kpi_ids = [kpi["super_kpi_id"] for kpi in pack.get("linked_kpis", []) if "super_kpi_id" in kpi]
                        break

        kpi_pack["imported_kpi_ids"] = imported_kpi_ids
        filter_query = {}
        if kpi_pack.get("sector") is not None:
            filter_query["sector"] = str(kpi_pack["sector"])
        kpis = await kpi_collection.find(filter_query).to_list(length=None)
        kpi_ids = [kpi["_id"] for kpi in kpis]
        kpi_pack["kpi_ids"] = kpi_ids

        return BaseResponse(status=True, message="KPI Pack retrieved successfully.", data=KPIPack(**kpi_pack))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

@router.put("/{kpi_pack_id}", response_model=BaseResponse[KPIPack])
async def update_kpi_pack(
    kpi_pack_id: PyObjectId,
    kpi_pack_update: KPIPackUpdate,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Update KPI Pack's details."""
    try:
        existing_kpi_pack = await collection.find_one({"_id": kpi_pack_id})
        if existing_kpi_pack is None:
            raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

        update_data = kpi_pack_update.model_dump(exclude_unset=True)
        if not update_data:
            raise HTTPException(status_code=400, detail="No update data provided")
        update_data["updated_at"] = datetime.now(timezone.utc)

        updated_kpi_pack = await collection.find_one_and_update(
            {"_id": kpi_pack_id}, {"$set": update_data}, return_document=ReturnDocument.AFTER
        )
        if updated_kpi_pack is None:
            raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

        description, change_details = extract_changes(existing_kpi_pack, update_data, updated_kpi_pack["name"])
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
                affected_entity="KPIPack",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="KPI Pack updated successfully.", data=KPIPack(**updated_kpi_pack))
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

@router.delete("/{kpi_pack_id}", response_model=BaseResponse)
async def delete_kpi_pack(
    kpi_pack_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a KPI Pack by its ID."""
    try:
        kpi_pack_to_delete = await collection.find_one({"_id": kpi_pack_id})
        if kpi_pack_to_delete is None:
            raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

        result = await collection.delete_one({"_id": kpi_pack_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted KPI Pack: {kpi_pack_to_delete['name']}",
            changes=[ChangeDetail(field=kpi_pack_to_delete['name'], previous_value=f"Has {kpi_pack_to_delete['name']}", new_value=f"{kpi_pack_to_delete['name']} Removed")],
            tenant_id=0,
            affected_entity="KPIPack",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message=f"KPI Pack {kpi_pack_id} deleted successfully.", data=None)
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.get("/{kpi_pack_id}/kpis", response_model=BaseResponse[list[SuperKPIImport]])
async def read_kpis_by_kpi_pack_id(
    kpi_pack_id: PyObjectId,
    client_id: int = 0,
    client_pack_id: int = 0,
    collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
    kpi_collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
    client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a list of KPIs for a specific KPI Pack based on sector and client_pack_id filter."""
    try:
        client_pack_id = client_pack_id + 1
        kpi_pack = await collection.find_one({"_id": kpi_pack_id})
        if kpi_pack is None:
            raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

        filter_query = {}
        if kpi_pack.get("sector") is not None:
            filter_query["sector"] = str(kpi_pack["sector"])
        if client_pack_id and client_pack_id > 0:
            filter_query["client_pack_id"] = {"$lte": client_pack_id }

        kpis = await kpi_collection.find(filter_query).to_list(length=None)
        client_linked_kpi_ids = []
        if client_id > 0:
            client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
            if client_kpis_doc:
                for pack in client_kpis_doc.get("kpi_packs", []):
                    if pack.get("kpi_pack_id") == kpi_pack_id:
                        for kpi in pack.get("linked_kpis", []):
                            if "super_kpi_id" in kpi and kpi["super_kpi_id"]:
                                client_linked_kpi_ids.append(str(kpi["super_kpi_id"]))
                        break

        for kpi in kpis:
            if str(kpi["_id"]) in client_linked_kpi_ids:
                kpi["is_imported"] = True
            else:
                kpi["is_imported"] = False
        return BaseResponse(
            status=True,
            message="KPIs retrieved successfully.",
            data=[SuperKPIImport(**kpi) for kpi in kpis]
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")
