from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorCollection

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.agents import KPIAgent
from src.models.base_response import BaseResponse
from src.schemas.collection_deps import get_agents_collection

router = APIRouter()


@router.get("/", tags=["Agents"])
async def read_agents(
    collection: AsyncIOMotorCollection = Depends(get_agents_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to read agents."""
    agents = await collection.find().to_list()
    return BaseResponse(
        status=True,
        message="Agents retrieved successfully.",
        data= [KPIAgent(**agent).model_dump(exclude={
            "created_at", "updated_at"
        }) for agent in agents]
    )