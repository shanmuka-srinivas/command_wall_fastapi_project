# from datetime import datetime, timezone
# from typing import List, Optional, Any
# from uuid import UUID
#
# from bson import ObjectId
# from fastapi import APIRouter, Depends, HTTPException, status, Body
# from motor.motor_asyncio import AsyncIOMotorCollection
# from pymongo import ReturnDocument
# from pymongo.errors import PyMongoError
# from pymongo.results import UpdateResult
#
# from src.core.middleware.logging import logger
# from src.models.base import PyObjectId
# from src.models.base_response import BaseResponse
# from src.models.kpi import KPI, KPICreate, KPIUpdate, KPIOverride, KPIConfig, KPIsResponseData
# from src.schemas.collection_deps import get_kpi_collection
#
# router = APIRouter()
#
#
# @router.post("/", response_model=BaseResponse[KPI], status_code=status.HTTP_201_CREATED)
# async def create_kpi(
#         kpi: KPICreate,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Create a new Key Performance Indicator (KPI) Template."""
#     try:
#         kpi_document = KPI(**kpi.model_dump())
#         kpi_dict = kpi_document.model_dump(by_alias=True, exclude=["id"])
#
#         result = await collection.insert_one(kpi_dict)
#         created_kpi = await collection.find_one({"_id": result.inserted_id})
#         if created_kpi is None:
#             raise HTTPException(status_code=500, detail="Failed to create and retrieve KPI.")
#
#         return BaseResponse(status=True, message="KPI created successfully.", data=KPI(**created_kpi))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.get("/", response_model=BaseResponse[KPIsResponseData])
# async def read_kpis(
#         page: int = 1,
#         page_size: int = 10,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Retrieve a list of KPIs with pagination using page and page_size."""
#     try:
#         skip = (page - 1) * page_size
#         limit = page_size
#         kpis = await collection.find().skip(skip).limit(limit).to_list(length=limit)
#         kpis_response_data = KPIsResponseData(
#             kpis=[KPI(**kpi) for kpi in kpis],
#         total_entries = await collection.count_documents({})
#         )
#         return BaseResponse(
#             status=True,
#             message="KPIs retrieved successfully.",
#             data=kpis_response_data
#         )
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.get("/{kpi_id}", response_model=BaseResponse[KPI])
# async def read_kpi(
#         kpi_id: PyObjectId,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Retrieve a single KPI by its ID."""
#     try:
#         kpi = await collection.find_one({"_id": kpi_id})
#         if kpi is None:
#             raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
#
#         return BaseResponse(status=True, message="KPI retrieved successfully.", data=KPI(**kpi))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.put("/{kpi_id}", response_model=BaseResponse[KPI])
# async def update_kpi(
#         kpi_id: PyObjectId,
#         kpi_update: KPIUpdate,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Update a KPI's base template details and/or its base configuration."""
#     try:
#         update_data = kpi_update.model_dump(exclude_unset=True)
#         if not update_data:
#             raise HTTPException(status_code=400, detail="No update data provided")
#         update_data["updated_at"] = datetime.utcnow()
#
#         updated_kpi = await collection.find_one_and_update(
#             {"_id": kpi_id}, {"$set": update_data}, return_document=ReturnDocument.AFTER
#         )
#         if updated_kpi is None:
#             raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
#
#         return BaseResponse(status=True, message="KPI updated successfully.", data=KPI(**updated_kpi))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.delete("/{kpi_id}", response_model=BaseResponse)
# async def delete_kpi(
#         kpi_id: PyObjectId,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Delete a KPI template and all its associated overrides."""
#     try:
#         result = await collection.delete_one({"_id": kpi_id})
#         if result.deleted_count == 0:
#             raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
#
#         return BaseResponse(status=True, message=f"KPI {kpi_id} deleted successfully.", data=None)
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# # --- CRUD for KPI Overrides ---
#
# @router.post("/{kpi_id}/overrides", response_model=BaseResponse[KPI])
# async def add_kpi_override(
#         kpi_id: PyObjectId,
#         override: KPIOverride,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Add an entity-specific override to a KPI."""
#     try:
#         kpi = await collection.find_one({"_id": kpi_id, "overrides.entity_id": override.entity_id})
#         if kpi:
#             raise HTTPException(
#                 status_code=409,
#                 detail=f"Override for entity {override.entity_id} already exists on KPI {kpi_id}"
#             )
#
#         override_dict = override.model_dump()
#         update_result = await collection.find_one_and_update(
#             {"_id": kpi_id},
#             {"$push": {"overrides": override_dict}, "$set": {"updated_at": datetime.utcnow()}},
#             return_document=ReturnDocument.AFTER
#         )
#         if update_result is None:
#             raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
#
#         # Wrap response in BaseResponse
#         return BaseResponse(status=True, message="KPI override added successfully.", data=KPI(**update_result))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.put("/{kpi_id}/overrides/{entity_id}", response_model=BaseResponse[KPI])
# async def update_kpi_override(
#         kpi_id: PyObjectId,
#         entity_id: UUID,
#         override_update: KPIConfig,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Update an existing entity-specific override for a KPI."""
#     try:
#         update_data = {f"overrides.$.{key}": val for key, val in override_update.model_dump().items()}
#         update_data["overrides.$.last_updated_at"] = datetime.utcnow()
#
#         updated_kpi = await collection.find_one_and_update(
#             {"_id": kpi_id, "overrides.entity_id": entity_id},
#             {"$set": update_data},
#             return_document=ReturnDocument.AFTER
#         )
#         if updated_kpi is None:
#             raise HTTPException(status_code=404, detail=f"Override for entity {entity_id} on KPI {kpi_id} not found")
#
#         # Wrap response in BaseResponse
#         return BaseResponse(status=True, message="KPI override updated successfully.", data=KPI(**updated_kpi))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
#
#
# @router.delete("/{kpi_id}/overrides/{entity_id}", response_model=BaseResponse[KPI])
# async def delete_kpi_override(
#         kpi_id: PyObjectId,
#         entity_id: UUID,
#         collection: AsyncIOMotorCollection = Depends(get_kpi_collection)
# ):
#     """Delete an entity-specific override from a KPI."""
#     try:
#         updated_kpi = await collection.find_one_and_update(
#             {"_id": kpi_id},
#             {"$pull": {"overrides": {"entity_id": entity_id}}},
#             return_document=ReturnDocument.AFTER
#         )
#         if updated_kpi is None:
#             raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
#
#         # Wrap response in BaseResponse
#         return BaseResponse(status=True, message="KPI override deleted successfully.", data=KPI(**updated_kpi))
#     except PyMongoError as e:
#         raise HTTPException(status_code=500, detail=f"Database error: {e}")
