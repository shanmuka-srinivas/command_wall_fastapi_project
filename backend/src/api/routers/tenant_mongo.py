from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from typing import List

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.core.tenant_schemas import TenantCreate, TenantRead, TenantUpdate
from src.models.tenant_mongo import TenantMongo
from src.models.base_response import BaseResponse
from src.schemas.collection_deps import get_tenants_collection
from src.models.base import PyObjectId

router = APIRouter(prefix="/tenants", tags=["Tenants"])


# ✅ Create Tenant
@router.post("/", response_model=BaseResponse[TenantRead], status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreate,
    collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    # Check if tenant ID already exists
    existing_id = await collection.find_one({"tenant_id": payload.tenant_id})
    if existing_id:
        raise HTTPException(status_code=400, detail="Tenant ID already exists")

    # Check if tenant name already exists
    existing_name = await collection.find_one({"tenant_name": payload.tenant_name})
    if existing_name:
        raise HTTPException(status_code=400, detail="Tenant name already exists")

    tenant = TenantMongo(
        tenant_id=payload.tenant_id,
        tenant_name=payload.tenant_name,
        is_active=payload.is_active
    )
    
    result = await collection.insert_one(tenant.model_dump(by_alias=True, exclude=["id"]))
    created_tenant = await collection.find_one({"_id": result.inserted_id})
    
    return BaseResponse(status=True, message="Tenant created successfully", data=TenantRead(**created_tenant))


# ✅ Get All Tenants
@router.get("/", response_model=BaseResponse[List[TenantRead]])
async def get_tenants(
    collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    tenants = []
    async for tenant in collection.find():
        tenants.append(TenantRead(**tenant))
    return BaseResponse(status=True, message="Tenants retrieved successfully", data=tenants)


# ✅ Get Tenant by ID
@router.get("/{tenant_id}", response_model=BaseResponse[TenantRead], status_code=200)
async def get_tenant(
    tenant_id: int, 
    collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    tenant = await collection.find_one({"tenant_id": tenant_id})
    if not tenant:
        # Return empty response with 200 status instead of 404
        return BaseResponse(status=True, message="Tenant not found", data=None)
    return BaseResponse(status=True, message="Tenant retrieved successfully", data=TenantRead(**tenant))


# ✅ Update Tenant
@router.put("/{tenant_id}", response_model=BaseResponse[TenantRead])
async def update_tenant(
    tenant_id: int,
    payload: TenantUpdate,
    collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")
    
    update_data["updated_at"] = {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}

    updated_tenant = await collection.find_one_and_update(
        {"tenant_id": tenant_id},
        {"$set": update_data},
        return_document=True
    )
    if not updated_tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    return BaseResponse(status=True, message="Tenant updated successfully", data=TenantRead(**updated_tenant))


# ✅ Delete Tenant
@router.delete("/{tenant_id}", response_model=BaseResponse, status_code=status.HTTP_200_OK)
async def delete_tenant(
    tenant_id: int, 
    collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    result = await collection.delete_one({"tenant_id": tenant_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Tenant not found")
    
    return BaseResponse(status=True, message="Tenant deleted successfully")