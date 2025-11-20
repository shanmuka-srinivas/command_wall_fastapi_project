
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import PyMongoError
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.alert_notifications import  AlertNotificationUpdate, AlertNotificationBase
from src.models.client_kpi import ClientKPI
from src.schemas.collection_deps import  get_client_kpis_collection, get_audit_logs_collection
from src.utils.utils import message_template_strings, create_audit_log_model, extract_changes, ChangeDetail
import copy

router = APIRouter()

@router.get("/{tenant_id}",)
async def read_alert_notifications(
        tenant_id: int,
        page: int = 1,
        page_size: int = 10,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a list of Alert Notifications with pagination."""
    try:
        res = []
        client_kpi = await client_kpis_collection.find_one({
            "client_id": tenant_id,
        })
        kpi_packs = client_kpi.get("kpi_packs", []) if client_kpi else []
        for pack in kpi_packs:
            for kpi in pack.get("linked_kpis", []):
                client_kpi_model= ClientKPI(**kpi)
                if client_kpi_model.alert_escalation_logic:
                    res.append(AlertNotificationBase(**client_kpi_model.model_dump(exclude={"id"},by_alias=True,exclude_unset=True),
                                                     kpi_id= client_kpi_model.id
                                                     ))
        page_res = res
        if page and page_size:
            start = (page - 1) * page_size
            end = start + page_size
            page_res = res[start:end]
        return BaseResponse(
            status=True,
            message="Alert notifications retrieved successfully.",
            data={
                "records": page_res,
                "total_entries": len(res)
            }
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

@router.get("/notification/{tenant_id}",)
async def get_single_alert_notification(
        tenant_id: int = None,
        kpi_id: PyObjectId = None,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve a single Alert Notification."""
    try:
        client_kpi = await client_kpis_collection.find_one({
            "client_id": tenant_id,
        })
        if not client_kpi:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message="Client not found",
                data=None
            )
        
        kpi_packs = client_kpi.get("kpi_packs", []) if client_kpi else []
        for pack in kpi_packs:
            for kpi in pack.get("linked_kpis", []):
                client_kpi_model= ClientKPI(**kpi)
                if client_kpi_model.id == kpi_id:
                    return BaseResponse(
                        status=True,
                        message="Alert notifications retrieved successfully.",
                        data=AlertNotificationBase(**client_kpi_model.model_dump(exclude={"status","id"},by_alias=True,exclude_unset=True),
                                                 kpi_id= client_kpi_model.id)
                    )
        
        # Return empty response with 200 status instead of 404
        return BaseResponse(
            status=True,
            message="Alert notification not found",
            data=None
        )
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")


@router.put("/{tenant_id}")
async def update_message_template(
    tenant_id: int,
    kpi_id: PyObjectId,
    alert_update: AlertNotificationUpdate,
    client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """Update an Alert Notification."""
    try:
        client_kpi_doc = await client_kpis_collection.find_one({"client_id": tenant_id})
        if not client_kpi_doc:
            raise HTTPException(status_code=404, detail=f"Client with id {tenant_id} not found")
        kpi_packs = client_kpi_doc.get("kpi_packs", [])
        updated = False
        updated_kpi = None
        existing_kpi_copy = None

        for pack in kpi_packs:
            for idx, kpi in enumerate(pack.get("linked_kpis", [])):
                client_kpi_model = ClientKPI(**kpi)
                if client_kpi_model.id == kpi_id:
                    if client_kpi_model.alert_escalation_logic is None:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Alert escalation not exist for KPI {kpi_id}. Cannot update.",
                        )
                    existing_kpi_copy = copy.deepcopy(client_kpi_model)

                    client_kpi_model.alert_escalation_logic.message_template = (
                        alert_update.message_template
                    )
                    updated_kpi = client_kpi_model.model_dump(
                        by_alias=True, exclude={"id"}, exclude_unset=True
                    )
                    pack["linked_kpis"][idx] = updated_kpi
                    updated = True
                    break
            if updated:
                break
        if not updated:
            raise HTTPException(
                status_code=404,
                detail=f"KPI with id {kpi_id} not found for client {tenant_id}",
            )
        update_result = await client_kpis_collection.update_one(
            {"client_id": tenant_id}, {"$set": {"kpi_packs": kpi_packs}}
        )
        if update_result.modified_count > 0 and existing_kpi_copy:
            description, change_details = extract_changes(existing_kpi_copy.alert_escalation_logic.model_dump(), alert_update.model_dump(exclude_unset=True), existing_kpi_copy.name)
            if description:
                actor_id = current_user.id
                actor_name = current_user.name
                actor_role_name = current_user.role_name
                actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
                audit_log = create_audit_log_model(
                    action_type="Update",
                    description=f"Updated Alert Notification for KPI: {existing_kpi_copy.name}",
                    changes=change_details,
                    tenant_id=tenant_id,
                    affected_entity="Alert Notification",
                    actor=actor
                )
                await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        return BaseResponse(
            status=True,
            message="Alert notification updated successfully.",
            data=updated_kpi,
        )
    except HTTPException as http_exc:
        raise http_exc
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"An error occurred while updating alert notification: {str(e)}",
            data=None,
        )


@router.get("/message-templates/",)
async def get_message_templates(
    current_user: AuthUser = Depends(get_current_user)
):
    """Retrieve message template strings."""
    try:
        return BaseResponse(
            status=True,
            message="Message templates retrieved successfully.",
            data=message_template_strings
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {e}")

def build_message_string(template: str,client_kpi:ClientKPI) -> str:
    if template == "kpi_name":
        template = template.replace("kpi_name",client_kpi.name or "")
    elif template == "kpi_description":
        template = template.replace("kpi_description",client_kpi.description or "")
    elif template == "kpi_unit":
        template = template.replace("kpi_unit",client_kpi.unit or "")
    elif template == "kpi_frequency":
        template = template.replace("kpi_frequency",client_kpi.frequency or "")
    elif template == "kpi_sector":
        template = template.replace("kpi_sector",client_kpi.sector or "")
    elif template == "kpi_category":
        template = template.replace("kpi_category",client_kpi.category or "")
    return template