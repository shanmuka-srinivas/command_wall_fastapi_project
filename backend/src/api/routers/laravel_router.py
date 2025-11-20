from fastapi import APIRouter, Depends

from src.core.middleware.auth import get_org_roles, get_current_user
from src.models.base_response import BaseResponse
from src.models.user_auth import RolesData, AuthResponse, User, AuthUser

router = APIRouter(
    prefix="/laravel",
    tags=["Laravel Integration"],
    responses={404: {"description": "Not found"}},
)

@router.get("/getUser")
async def get_laravel_user(
        user:AuthUser =Depends(get_current_user),
):
    try:
        if not user:
            return BaseResponse(
                status= False,
                message="No user found",
                data=None
            )
        return BaseResponse(
            status=True,
            message="User fetched successfully",
            data=user
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error fetching user: {str(e)}",
            data=None
        )

@router.get("/orgRoles")
async def get_laravel_roles(
        org_roles:RolesData = Depends(get_org_roles),
        current_user: AuthUser = Depends(get_current_user)
):
    try:
        if not org_roles.roles:
            return BaseResponse(
                status= False,
                message="No roles found for the organization",
                data=None
            )
        return BaseResponse(
            status=True,
            message="Roles fetched successfully",
            data=org_roles
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error fetching roles: {str(e)}",
            data=None
        )