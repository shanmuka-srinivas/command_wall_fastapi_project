from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from typing import List

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.core.tenant_schemas import TenantDataSourceCreate, TenantDataSourceRead, TenantDataSourceUpdate
from src.models.tenant_mongo import TenantDataSourceMongo
from src.models.base_response import BaseResponse
from src.schemas.collection_deps import get_tenant_data_sources_collection, get_tenants_collection, get_data_sources_collection
from src.models.base import PyObjectId

router = APIRouter(prefix="/tenant-datasources", tags=["Tenant-DataSources"])


# ✅ Create TenantDataSource
@router.post("/", response_model=BaseResponse[TenantDataSourceRead], status_code=status.HTTP_201_CREATED)
async def create_tenant_datasource(
    payload: TenantDataSourceCreate,
    tenant_data_sources_collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    tenants_collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    # Validate tenant exists
    tenant = await tenants_collection.find_one({"tenant_id": payload.tenant_id})
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate data source exists
    source = await data_sources_collection.find_one({"_id": payload.source_id})
    if not source:
        raise HTTPException(status_code=404, detail="Data source not found")

    # Check if relationship already exists
    existing = await tenant_data_sources_collection.find_one({
        "tenant_id": payload.tenant_id,
        "source_id": str(payload.source_id)
    })
    if existing:
        raise HTTPException(status_code=400, detail="TenantDataSource already exists")

    tenant_ds = TenantDataSourceMongo(
        tenant_id=payload.tenant_id,
        source_id=payload.source_id,
        is_enabled=payload.is_enabled,
        configuration=payload.configuration
    )
    
    result = await tenant_data_sources_collection.insert_one(tenant_ds.model_dump(by_alias=True, exclude=["id"]))
    created_tenant_ds = await tenant_data_sources_collection.find_one({"_id": result.inserted_id})
    
    return BaseResponse(
        status=True, 
        message="Tenant DataSource created successfully", 
        data=TenantDataSourceRead(**created_tenant_ds)
    )


# ✅ Get all TenantDataSources
@router.get("/", response_model=BaseResponse[List[TenantDataSourceRead]])
async def get_all_tenant_datasources(
    collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    tenant_data_sources = []
    async for tenant_ds in collection.find():
        tenant_data_sources.append(TenantDataSourceRead(**tenant_ds))
    return BaseResponse(
        status=True, 
        message="Tenant DataSources retrieved successfully", 
        data=tenant_data_sources
    )


# ✅ Get TenantDataSource by ID
@router.get("/{tenant_datasource_id}", response_model=BaseResponse[TenantDataSourceRead], status_code=200)
async def get_tenant_datasource_by_id(
    tenant_datasource_id: PyObjectId, 
    collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    tenant_ds = await collection.find_one({"_id": tenant_datasource_id})
    if not tenant_ds:
        # Return empty response with 200 status instead of 404
        return BaseResponse(
            status=True,
            message="TenantDataSource not found",
            data=None
        )
    return BaseResponse(
        status=True, 
        message="Tenant DataSource retrieved successfully", 
        data=TenantDataSourceRead(**tenant_ds)
    )


# ✅ Get all DataSources for a Tenant
@router.get("/tenant/{tenant_id}", response_model=BaseResponse[List[TenantDataSourceRead]])
async def get_tenant_data_sources(
    tenant_id: int, 
    collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    cursor = collection.find({"tenant_id": tenant_id})
    tenant_data_sources = []
    async for tenant_ds in cursor:
        tenant_data_sources.append(TenantDataSourceRead(**tenant_ds))
    return BaseResponse(
        status=True, 
        message="Tenant DataSources retrieved successfully", 
        data=tenant_data_sources
    )


# ✅ Update TenantDataSource by ID
@router.put("/{tenant_datasource_id}", response_model=BaseResponse[TenantDataSourceRead])
async def update_tenant_datasource(
    tenant_datasource_id: PyObjectId,
    payload: TenantDataSourceUpdate,
    collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    update_data["updated_at"] = {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}

    updated_tenant_ds = await collection.find_one_and_update(
        {"_id": tenant_datasource_id},
        {"$set": update_data},
        return_document=True
    )
    if not updated_tenant_ds:
        raise HTTPException(status_code=404, detail="TenantDataSource not found")
    
    return BaseResponse(
        status=True, 
        message="Tenant DataSource updated successfully", 
        data=TenantDataSourceRead(**updated_tenant_ds)
    )


# ✅ Delete TenantDataSource by ID
@router.delete("/{tenant_datasource_id}", response_model=BaseResponse, status_code=status.HTTP_200_OK)
async def delete_tenant_datasource(
    tenant_datasource_id: PyObjectId, 
    collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    result = await collection.delete_one({"_id": tenant_datasource_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="TenantDataSource not found")
    
    return BaseResponse(status=True, message="Tenant DataSource deleted successfully")