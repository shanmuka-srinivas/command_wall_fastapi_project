from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Query
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.asynchronous.collection import ReturnDocument

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.core.tenant_schemas import DataSourceCreate, DataSourceRead, DataSourceUpdate
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.tenant_mongo import DataSourceMongo
from src.schemas.collection_deps import get_data_sources_collection, get_tenant_data_sources_collection

router = APIRouter(prefix="/datasources", tags=["Data Sources"])


# ✅ Create Data Source
@router.post("/", response_model=BaseResponse[DataSourceRead], status_code=status.HTTP_201_CREATED)
async def create_data_source(
    payload: DataSourceCreate,
    collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    # Check if data source name already exists
    existing = await collection.find_one({"source_name": payload.source_name})
    if existing:
        raise HTTPException(status_code=400, detail="Data source name already exists")

    data_source = DataSourceMongo(
        source_name=payload.source_name,
        source_type=payload.source_type,
        source_image_url=payload.source_image_url,
        description=payload.description,
        is_active=payload.is_active
    )
    
    result = await collection.insert_one(data_source.model_dump(by_alias=True, exclude=["id"]))
    created_source = await collection.find_one({"_id": result.inserted_id})
    
    return BaseResponse(
        status=True, 
        message="Data source created successfully", 
        data=DataSourceRead(**created_source)
    )


# ✅ Get All Data Sources
@router.get("/", response_model=BaseResponse[List[DataSourceRead]])
async def get_all_data_sources(
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    tenant_id: Optional[int] = Query(None),
    data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    tenant_data_sources_collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    skip = (page - 1) * page_size
    limit = page_size

    # Get total count for pagination
    total_count = await data_sources_collection.count_documents({})
    # Get data sources with pagination
    cursor = data_sources_collection.find().skip(skip).limit(limit)
    data_sources = []
    async for source in cursor:
        # Determine if connected to a specific tenant
        is_connected = False
        if tenant_id is not None:
            tenant_conn = await tenant_data_sources_collection.find_one({
                "source_id": str(source["_id"]),  # Using _id instead of source_id
                "tenant_id": tenant_id
            })
            is_connected = tenant_conn is not None
        
        source["is_tenant_connected"] = is_connected
        data_sources.append(DataSourceRead(**source))

    return BaseResponse(
        status=True,
        message="Data sources retrieved successfully",
        data=data_sources
    )


# ✅ Get Data Source by ID
@router.get("/{source_id}", response_model=BaseResponse[DataSourceRead], status_code=200)
async def get_data_source_by_id(
    source_id: PyObjectId, 
    collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    source = await collection.find_one({"_id": source_id})
    if not source:
        # Return empty response with 200 status instead of 404
        return BaseResponse(status=True, message="Data source not found", data=None)
    return BaseResponse(status=True, message="Data source retrieved successfully", data=DataSourceRead(**source))


# ✅ Update Data Source
@router.put("/{source_id}", response_model=BaseResponse[DataSourceRead])
async def update_data_source(
    source_id: PyObjectId,
    payload: DataSourceUpdate,
    collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    update_data["updated_at"] = datetime.utcnow()

    updated_source = await collection.find_one_and_update(
        {"_id": source_id},
        {"$set": update_data},
        return_document=ReturnDocument.AFTER
    )
    if not updated_source:
        raise HTTPException(status_code=404, detail="Data source not found")
    
    return BaseResponse(status=True, message="Data source updated successfully", data=DataSourceRead(**updated_source))


# ✅ Delete Data Source
@router.delete("/{source_id}", response_model=BaseResponse, status_code=status.HTTP_200_OK)
async def delete_data_source(
    source_id: PyObjectId,
    data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    tenant_data_sources_collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    # Check if any tenants are using this data source
    tenant_usage = await tenant_data_sources_collection.find_one({"source_id": source_id})
    if tenant_usage:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete data source. It is being used by one or more tenants."
        )

    result = await data_sources_collection.delete_one({"_id": source_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Data source not found")
    
    return BaseResponse(status=True, message="Data source deleted successfully")