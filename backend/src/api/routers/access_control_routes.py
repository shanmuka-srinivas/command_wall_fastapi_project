from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from motor.motor_asyncio import AsyncIOMotorCollection
from starlette import status
from src.core.middleware.auth import get_current_user, get_org_roles
from src.models.access_control import AccessControlBase, AccessControlCreate, AccessControlUpdate
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.user_auth import AuthUser
from src.schemas.collection_deps import get_access_control_collection, get_audit_logs_collection
from src.utils.utils import compute_display_string, create_audit_log_model, extract_changes
from src.models.audit_logs import ChangeDetail, AuditActor

router = APIRouter()


@router.post("/create_access_control", response_model=BaseResponse[AccessControlBase], status_code=status.HTTP_201_CREATED)
async def create_access_control(
    access_control: AccessControlCreate,
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    db: AsyncIOMotorCollection = Depends(get_access_control_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a new access control entry.
    """
    try:
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        access_control_data = access_control.model_dump()
        # if access_control.time_restrictions:
        #     access_control_data["time_restrictions"]["display_string"] = compute_display_string(
        #         access_control.time_restrictions.start_datetime,
        #         access_control.time_restrictions.end_datetime
        #     )
        # access_control_data["is_enabled_status"] = bool(access_control.access_role_name)
        insert_result = await db.insert_one(
            AccessControlBase(**access_control_data).model_dump(by_alias=True, exclude_none=True)
        )
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created {access_control.role.role_name}",
            changes=[ChangeDetail(field=access_control.role.role_name, previous_value=None, new_value=f"New {access_control.role.role_name}")],
            tenant_id=access_control.tenant_id,
            affected_entity= "Access Control",
            actor=actor
        )
        insert_data = audit_log.model_dump(by_alias=True, exclude_none=False, exclude={"id"})
        result = await audit_db.insert_one(insert_data)
        audit_log.id = result.inserted_id
        access_control_data["_id"] = insert_result.inserted_id
        new_access_control = AccessControlBase(**access_control_data)
        return BaseResponse(
            status=True,
            message="Access control created successfully",
            data=new_access_control
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )


@router.get("/get_access_control/{access_control_id}", response_model=BaseResponse[AccessControlBase])
async def get_access_control(
        access_control_id: PyObjectId,
        db: AsyncIOMotorCollection = Depends(get_access_control_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """
    Get a single access control entry by MongoDB ObjectId.
    """
    try:
        # Query MongoDB directly using the ObjectId
        access_control = await db.find_one({"_id": access_control_id})
        if access_control:
            return BaseResponse(
                status=True,
                message="Access control found",
                data=AccessControlBase(**access_control),
            )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=BaseResponse(status=False, message="Access control not found", data=None).model_dump(),
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )


@router.get("/get_all_access_controls/{tenant_id}", response_model=BaseResponse[dict])
async def get_all_access_controls(
        tenant_id: int,
        page: int = 1,
        page_size: int = 10,
        db: AsyncIOMotorCollection = Depends(get_access_control_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """
    Get all access control entries by tenant_id with pagination.
    """
    try:
        access_controls = await db.find({"tenant_id": tenant_id}).to_list(length=None)
        total_entries = len(access_controls)

        if total_entries == 0:
            json_data = {
                "access_role_name": "Client Admin",
                "role": {
                    "role_name": "Client Admin",
                    "role_description": "This is a Access Control",
                    "user_group": []
                },
                "entity_mapping": [],
                "permissions": [
                    {
                        "module_name": "KPI Dashboard",
                        "view_permission": True,
                        "edit_permission": True,
                        "configure_permission": True,
                        "admin_permission": True
                    },
                    {
                        "module_name": "KPI Wizard",
                        "view_permission": True,
                        "edit_permission": True,
                        "configure_permission": True,
                        "admin_permission": True
                    },
                    {
                        "module_name": "Agent Console",
                        "view_permission": True,
                        "edit_permission": True,
                        "configure_permission": True,
                        "admin_permission": True
                    },
                    {
                        "module_name": "Alerts & Notifications",
                        "view_permission": True,
                        "edit_permission": True,
                        "configure_permission": True,
                        "admin_permission": True
                    }
                ],
                "time_restrictions": {
                    "start_datetime": None,
                    "end_datetime": None,
                },
                "audit_trail_logging": None,
                "override_rules": [],
                "is_enabled_status": None
            }
            default_record = AccessControlBase(**json_data, tenant_id=tenant_id)
            await db.insert_one(default_record.model_dump(by_alias=True, exclude=["id"]))
            access_controls = await db.find({"tenant_id": tenant_id}).to_list(length=None)

        start = (page - 1) * page_size
        end = start + page_size
        paginated_controls = access_controls[start:end]
        records = [AccessControlBase(**ctrl) for ctrl in paginated_controls]
        return BaseResponse(
            status=True,
            message="Access controls retrieved",
            data={
                "records": records,
                "total_entries": len(records),
            },
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )


@router.put("/update_access_control/{access_control_id}", response_model=BaseResponse[AccessControlBase])
async def update_access_control(
    access_control_id: PyObjectId,
    access_control: AccessControlUpdate,
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    db: AsyncIOMotorCollection = Depends(get_access_control_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Update an access control entry with audit logging.
    """
    try:
        val1 = access_control.role.role_name
        existing_access_control = await db.find_one({"_id": access_control_id})
        if not existing_access_control:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Access control not found", data=None).model_dump(),
            )
        update_data = access_control.model_dump(exclude_unset=True)
        if update_data:
            update_result = await db.update_one(
                {"_id": access_control_id},
                {"$set": update_data}
            )
            if update_result.modified_count == 1:
                updated_access_control = await db.find_one({"_id": access_control_id})
                description, change_details = extract_changes(existing_access_control, update_data, val1)
                if description:
                    actor_id = current_user.id
                    actor_name = current_user.name
                    actor_role_name = current_user.role_name
                    actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
                    audit_log = create_audit_log_model(
                        action_type="Update",
                        description=description,
                        changes=change_details,
                        tenant_id=existing_access_control["tenant_id"],
                        affected_entity= "Access Control",
                        actor=actor
                    )
                    insert_data = audit_log.model_dump(by_alias=True, exclude_none=False, exclude={"id"})
                    result = await audit_db.insert_one(insert_data)
                    audit_log.id = result.inserted_id
                return BaseResponse(
                    status=True,
                    message="Access control updated",
                    data=AccessControlBase(**updated_access_control),
                )
        return BaseResponse(
            status=True,
            message="No changes detected",
            data=AccessControlBase(**existing_access_control),
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )


@router.delete("/delete_access_control/{access_control_id}", response_model=BaseResponse)
async def delete_access_control(
    access_control_id: PyObjectId,
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    db: AsyncIOMotorCollection = Depends(get_access_control_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Delete an access control entry.
    """
    try:
        access_control = await db.find_one({"_id": access_control_id})
        if not access_control:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Access control not found", data=None).model_dump(),
            )
        tenant_id = access_control["tenant_id"]
        affected_entity = access_control.get("role", {}).get("role_name")
        delete_result = await db.delete_one({"_id": access_control_id})
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted {affected_entity}",
            changes=[ChangeDetail(field=affected_entity, previous_value=f"Has {affected_entity}", new_value=f"{affected_entity} Removed")],
            tenant_id=tenant_id,
            affected_entity="Access Control",
            actor=actor
        )
        insert_data = audit_log.model_dump(by_alias=True, exclude_none=False, exclude={"id"})
        result = await audit_db.insert_one(insert_data)
        audit_log.id = result.inserted_id
        if delete_result.deleted_count == 1:
            return BaseResponse(status=True, message="Access control deleted")
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )
