import uuid
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.base import PyObjectId
from src.schemas.collection_deps import get_data_sources_collection
from src.models.base_response import BaseResponse
from src.models.configure_api_models import Bitrix24Config, QuickBooksConfig


router = APIRouter(prefix="/configure-api", tags=["Configure Fields"])

@router.get("/")
async def get_configure_fields(
    source_id: PyObjectId,
    data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        # Get data source from MongoDB using _id
        db_datasource_source = await data_sources_collection.find_one({"_id": source_id})

        if not db_datasource_source:
            raise HTTPException(status_code=404, detail="DataSource Source ID not found")

        if db_datasource_source["source_name"] == "Bitrix24":
            return BaseResponse(
                status=True,
                message="Successfully Retrieved Fields for Bitrix24",
                data=Bitrix24Config(
                    datasource_name=db_datasource_source["source_name"]
                ).model_dump(),
            )

        elif db_datasource_source["source_name"] == "QuickBooks":
            return BaseResponse(
                status=True,
                message="Successfully Retrieved Fields for QuickBooks",
                data=QuickBooksConfig(
                    datasource_name=db_datasource_source["source_name"]
                ).model_dump(),
            )
        elif db_datasource_source["source_name"] == "File Upload":
            return BaseResponse(
                status=True,
                message="Successfully Retrieved Fields for File Upload",
                data={},
            )

        else:
            raise HTTPException(status_code=400, detail=f"Unsupported DataSource: {db_datasource_source['source_name']}")

    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error occurred: {str(e)}")