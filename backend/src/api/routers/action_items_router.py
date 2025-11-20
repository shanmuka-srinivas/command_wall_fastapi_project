from fastapi import APIRouter, Depends, status, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse
from typing import List, Optional, Union, Any
from motor.motor_asyncio import AsyncIOMotorCollection
from datetime import datetime 
from pydantic import BaseModel
import json
import os
from pathlib import Path

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.schemas.collection_deps import get_action_items_collection, get_action_item_history_collection, get_audit_logs_collection
from src.models.action_items import (
    ActionItem, ActionItemHistory, ActionItemCreate, ActionItemUpdate,
    ActionItemStatusUpdate, ActionItemComment, ActionItemResponse, 
    ActionItemSummary, ActionItemStatus, ActionItemPriority,
    TriggerSource, AssignmentType, FieldChange, ActivityFeedItem, ActivityFeedResponse, TriggerObject, AuditLogItem
)
from src.models.base_response import BaseResponse
from src.models.base import PyObjectId
from src.models.audit_logs import AuditLogs
from src.utils.utils import create_audit_log_model, ChangeDetail

router = APIRouter()


async def generate_action_item_id(action_items_db: AsyncIOMotorCollection, tenant_id: int) -> str:
    """
    Generate a human-readable ID in format A-<number>.
    The number is based on the count of action items for the tenant + 1.
    """
    try:
        # Count existing action items for this tenant
        count = await action_items_db.count_documents({"tenant_id": tenant_id})
        
        # Generate ID as A-<count + 1>
        action_item_id = f"A-{count + 1}"
        
        # Ensure uniqueness by checking if this ID already exists
        # (in case of concurrent requests)
        existing_item = await action_items_db.find_one({"action_item_id": action_item_id, "tenant_id": tenant_id})
        
        if existing_item:
            # If exists, increment until we find a unique one
            counter = count + 2
            while True:
                action_item_id = f"A-{counter}"
                existing_item = await action_items_db.find_one({"action_item_id": action_item_id, "tenant_id": tenant_id})
                if not existing_item:
                    break
                counter += 1
        
        return action_item_id
        
    except Exception as e:
        # Fallback to timestamp-based ID if there's an error
        timestamp = int(datetime.now().timestamp())
        return f"A-{timestamp}"


def create_detailed_history_entry(
    action_item_object_id: PyObjectId,
    action_item_id: str,
    action_type: str,
    changed_by: int,
    changed_by_name: str,
    changed_by_email: Optional[str] = None,
    comment: Optional[str] = None,
    field_changes: Optional[List[FieldChange]] = None,
    metadata: Optional[dict] = None,
    tenant_id: int = None
) -> ActionItemHistory:
    """
    Create a detailed history entry with comprehensive activity tracking.
    """
    return ActionItemHistory(
        action_item_object_id=action_item_object_id,
        action_item_id=action_item_id,
        action_type=action_type,
        changed_by=changed_by,
        changed_by_name=changed_by_name,
        changed_by_email=changed_by_email,
        comment=comment,
        field_changes=field_changes,
        metadata=metadata,
        tenant_id=tenant_id
    )


def get_field_display_name(field_name: str) -> str:
    """
    Get human-readable display name for field names.
    """
    field_display_names = {
        "title": "Title",
        "description": "Description", 
        "priority": "Priority",
        "status": "Status",
        "due_date": "Due Date",
        "trigger": "Trigger Source",
        "assigned_to": "Assigned To",
        "attachments": "Attachments",
        "tags": "Tags"
    }
    return field_display_names.get(field_name, field_name.title())


def format_field_value(value: Any, field_name: str) -> str:
    """
    Format field values for display in activity feed.
    """
    if value is None:
        return "None"
    
    if field_name == "assigned_to" and isinstance(value, dict):
        return f"{value.get('name', 'Unknown')} ({value.get('type', 'Unknown')})"
    
    if field_name == "trigger" and isinstance(value, dict):
        source = value.get('source', 'Unknown')
        if source == 'KPI' and value.get('kpi_name'):
            return f"KPI: {value.get('kpi_name')}"
        elif source == 'Agent' and value.get('kpi_agent_name'):
            return f"Agent: {value.get('kpi_agent_name')}"
        elif source == 'Manual':
            return "Manual"
        else:
            return f"{source}"
    
    if field_name == "attachments" and isinstance(value, list):
        return f"{len(value)} file(s)"
    
    if field_name == "tags" and isinstance(value, list):
        return ", ".join(value) if value else "None"
    
    if field_name == "due_date" and isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    
    return str(value)


# Request Models for GET operations
class GetActionItemRequest(BaseModel):
    """Request model for getting a single action item"""
    tenant_id: int
    action_item_id: str  # Human-readable ID like "A-1", "A-2", etc.


class AgentFilter(BaseModel):
    """Model for agent filter"""
    agent_id: str
    agent_name: str


class GetActionItemsRequest(BaseModel):
    """Request model for getting action items with filters"""
    tenant_id: int
    page: int = 1
    page_size: int = 10
    status_filter: Optional[List[ActionItemStatus]] = None
    priority_filter: Optional[List[ActionItemPriority]] = None
    assigned_to_type: Optional[AssignmentType] = None
    assigned_to_id: Optional[Union[int, str]] = None
    trigger_source_filter: Optional[List[TriggerSource]] = None
    due_date_filter: Optional[datetime] = None
    source_filter: Optional[List[AgentFilter]] = None


class GetMyActionItemsRequest(BaseModel):
    """Request model for getting user's action items"""
    tenant_id: int
    user_id: int
    page: int = 1
    page_size: int = 10
    status_filter: Optional[List[ActionItemStatus]] = None


class GetSummaryRequest(BaseModel):
    """Request model for getting action items summary"""
    tenant_id: int


class DeleteActionItemRequest(BaseModel):
    """Request model for deleting action item"""
    tenant_id: int
    action_item_id: str  # Human-readable ID like "A-1", "A-2", etc.
    deleted_by: int
    deleted_by_name: str


@router.post("/create", response_model=BaseResponse[ActionItem], status_code=status.HTTP_201_CREATED)
async def create_action_item(
    action_item_data: ActionItemCreate,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a new action item.
    All parameters including tenant_id, created_by, created_by_name are in the request body.
    Attachments should be S3 URLs (files must be uploaded to S3 first).
    """
    try:
        # Generate action item ID
        action_item_id = await generate_action_item_id(action_items_db, action_item_data.tenant_id)
        
        # Create the action item
        action_item_data_dict = action_item_data.model_dump()
        action_item_data_dict["updated_by"] = action_item_data.created_by
        action_item_data_dict["updated_by_name"] = action_item_data.created_by_name
        action_item_data_dict["action_item_id"] = action_item_id
        
        # Provide default trigger if none provided
        if action_item_data_dict.get("trigger") is None:
            action_item_data_dict["trigger"] = TriggerObject(
                source=TriggerSource.MANUAL,
                trigger_reason="Manual creation",
                trigger_timestamp=datetime.now()
            )
        
        action_item = ActionItem(
            **action_item_data_dict,
            status=ActionItemStatus.OPEN
        )
        
        result = await action_items_db.insert_one(
            action_item.model_dump(by_alias=True, exclude=["id"])
        )
        
        # Create detailed history entry for creation
        field_changes = [
            FieldChange(
                field_name="title",
                new_value=action_item_data.title,
                change_type="created",
                display_name="Title"
            ),
            FieldChange(
                field_name="description", 
                new_value=action_item_data.description,
                change_type="created",
                display_name="Description"
            ),
            FieldChange(
                field_name="priority",
                new_value=action_item_data.priority.value,
                change_type="created", 
                display_name="Priority"
            ),
            FieldChange(
                field_name="trigger",
                new_value=format_field_value(action_item.trigger.model_dump() if action_item.trigger else None, "trigger"),
                change_type="created",
                display_name="Trigger Source"
            ),
            FieldChange(
                field_name="assigned_to",
                new_value=format_field_value(action_item_data.assigned_to, "assigned_to"),
                change_type="created",
                display_name="Assigned To"
            )
        ]
        
        history_entry = create_detailed_history_entry(
            action_item_object_id=result.inserted_id,
            action_item_id=action_item_id,
            action_type="created",
            changed_by=action_item_data.created_by,
            changed_by_name=action_item_data.created_by_name,
            comment=f"Action item {action_item_id} created",
            field_changes=field_changes,
            tenant_id=action_item_data.tenant_id
        )
        
        await history_db.insert_one(
            history_entry.model_dump(by_alias=True, exclude=["id"])
        )
        
        # Create audit log
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="CREATE",
            description=f"Created action item {action_item_id}: {action_item_data.title}",
            changes=[ChangeDetail(field="title", new_value=action_item_data.title)],
            tenant_id=action_item_data.tenant_id,
            affected_entity="ActionItem",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        # Return created action item
        created_item = await action_items_db.find_one({"_id": result.inserted_id})
        
        return BaseResponse(
            status=True,
            message=f"Action item created successfully with ID {action_item_id}",
            data=ActionItem(**created_item)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/create-with-files", response_model=BaseResponse[ActionItem], status_code=status.HTTP_201_CREATED)
async def create_action_item_with_files(
    tenant_id: int = Form(...),
    created_by: int = Form(...),
    created_by_name: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    priority: str = Form(...),
    trigger_source: str = Form(...),
    assigned_to: str = Form(...),  # JSON string
    trigger_source_id: Optional[str] = Form(None),
    kpi_name: Optional[str] = Form(None),
    kpi_agent_name: Optional[str] = Form(None),
    trigger_reason: Optional[str] = Form(None),
    due_date: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),  # JSON array as string
    files: List[UploadFile] = File(None),
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a new action item with file attachments.
    Accepts multipart/form-data with files.
    Files are uploaded to S3 and URLs are stored in the action item.
    """
    try:
        # Parse JSON fields
        assigned_to_dict = json.loads(assigned_to)
        tags_list = json.loads(tags) if tags else None
        
        # Upload files to S3 (implement your S3 upload logic here)
        attachment_urls = []
        if files:
            for file in files:
                # TODO: Implement S3 upload
                # For now, we'll create a placeholder URL pattern
                # In production, replace this with actual S3 upload
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                s3_url = f"https://commandwall-bucket.s3.amazonaws.com/{tenant_id}/action-items/{timestamp}_{file.filename}"
                
                # Actual S3 upload would be here:
                # s3_client.upload_fileobj(file.file, bucket, key)
                
                attachment_urls.append(s3_url)
        
        # Create action item data
        trigger_object = TriggerObject(
            source=TriggerSource(trigger_source),
            kpi_id=PyObjectId(trigger_source_id) if trigger_source_id and trigger_source == "KPI" else None,
            kpi_name=kpi_name if trigger_source == "KPI" else None,
            kpi_agent_id=PyObjectId(trigger_source_id) if trigger_source_id and trigger_source == "Agent" else None,
            kpi_agent_name=kpi_agent_name if trigger_source == "Agent" else None,
            trigger_reason=trigger_reason,
            trigger_timestamp=datetime.now()
        )
        
        action_item_create = ActionItemCreate(
            tenant_id=tenant_id,
            title=title,
            description=description,
            priority=ActionItemPriority(priority),
            trigger=trigger_object,
            assigned_to=assigned_to_dict,
            created_by=created_by,
            created_by_name=created_by_name,
            attachments=attachment_urls,
            tags=tags_list,
            due_date=datetime.fromisoformat(due_date) if due_date else None
        )
        
        # Generate human-readable ID
        action_item_id = await generate_action_item_id(action_items_db, tenant_id)
        
        # Create the action item
        action_item_data_dict = action_item_create.model_dump()
        action_item_data_dict["updated_by"] = created_by
        action_item_data_dict["updated_by_name"] = created_by_name
        action_item_data_dict["action_item_id"] = action_item_id
        
        action_item = ActionItem(
            **action_item_data_dict,
            status=ActionItemStatus.OPEN
        )
        
        result = await action_items_db.insert_one(
            action_item.model_dump(by_alias=True, exclude=["id"])
        )
        
        # Create history entry
        attachment_text = f" with {len(attachment_urls)} attachment(s)" if attachment_urls else ""
        history_entry = ActionItemHistory(
            action_item_id=result.inserted_id,
            status_change=f"Created -> {ActionItemStatus.OPEN}",
            comment=f"Action item created with ID {action_item_id}{attachment_text}",
            changed_by=created_by,
            changed_by_name=created_by_name
        )
        
        await history_db.insert_one(
            history_entry.model_dump(by_alias=True, exclude=["id"])
        )
        
        # Create audit log
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="CREATE",
            description=f"Created action item {action_item_id}: {title} with {len(attachment_urls)} attachment(s)",
            changes=[ChangeDetail(field="title", new_value=title)],
            tenant_id=tenant_id,
            affected_entity="ActionItem",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        # Return created action item
        created_item = await action_items_db.find_one({"_id": result.inserted_id})
        
        return BaseResponse(
            status=True,
            message=f"Action item created successfully with ID {action_item_id} and {len(attachment_urls)} attachment(s)",
            data=ActionItem(**created_item)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/get-item", response_model=BaseResponse[ActionItemResponse])
async def get_action_item(
    request_data: GetActionItemRequest,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get a single action item with its history, recent activities, and audit logs.
    tenant_id and action_item_id are in the request body.
    Returns last 10 activities and audit logs for this specific action item.
    """
    try:
        # Get action item with tenant validation using human-readable ID
        action_item = await action_items_db.find_one({
            "action_item_id": request_data.action_item_id,
            "tenant_id": request_data.tenant_id
        })
        
        if not action_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        # Get full history using ObjectId, with legacy fallback to human-readable ID
        history_query = {
            "$or": [
                {"action_item_object_id": action_item["_id"]},
                {"action_item_id": request_data.action_item_id}
            ]
        }
        history_cursor = history_db.find(history_query).sort("timestamp", -1)
        history = await history_cursor.to_list(length=None)
        
        # Get last 10 recent activities for this specific action item
        recent_activities = []
        try:
            activity_query = {
                "$or": [
                    {"action_item_object_id": action_item["_id"]},
                    {"action_item_id": request_data.action_item_id}
                ]
            }
            activity_cursor = history_db.find(activity_query).sort("timestamp", -1).limit(10)
            activity_items = await activity_cursor.to_list(length=10)
            
            for item in activity_items:
                action_description = generate_action_description(item)
                
                # Get human_readable_id from action_item_id field
                human_readable_id = item.get("action_item_id") or request_data.action_item_id
                
                # Get metadata, ensuring it's a dict if present, or None
                metadata = item.get("metadata")
                if metadata is not None and not isinstance(metadata, dict):
                    metadata = None  # Invalid metadata format
                
                activity_item = ActivityFeedItem(
                    id=str(item["_id"]),
                    action_type=item.get("action_type", "unknown"),
                    action_description=action_description,
                    changed_by=item.get("changed_by_name") or f"User {item.get('changed_by', 'Unknown')}",
                    changed_by_email=item.get("changed_by_email"),
                    timestamp=item.get("timestamp"),
                    field_changes=item.get("field_changes"),
                    metadata=metadata,
                    action_item_id=human_readable_id,
                    human_readable_id=human_readable_id
                )
                recent_activities.append(activity_item)
        except Exception as activity_error:
            print(f"Error fetching recent activities: {activity_error}")
            recent_activities = []
        
        # Get last 10 audit logs for this specific action item
        recent_audit_logs = []
        try:
            # Fetch audit logs for this specific action item using the ID
            # Escape special regex characters in action_item_id (e.g., "A-12" -> "A-12" is fine, but be safe)
            escaped_action_item_id = request_data.action_item_id.replace("-", r"\-")
            escaped_mongo_id = str(action_item['_id']).replace("-", r"\-")
            
            # Build query to match action item in description
            audit_query = {
                "tenant_id": request_data.tenant_id,
                "affected_entity": "ActionItem",
                "description": {
                    "$regex": f".*{escaped_action_item_id}.*|.*{escaped_mongo_id}.*",
                    "$options": "i"
                }
            }
            
            # Fetch audit logs matching this action item
            audit_cursor = audit_db.find(audit_query).sort("date_time", -1).limit(10)
            audit_items = await audit_cursor.to_list(length=10)
            
            for item in audit_items:
                actor = item.get("actor", {}) or {}
                values_changes = item.get("values_changes", {}) or {}
                
                # Extract actor name - handle both dict and nested structures
                performed_by = "Unknown User"
                if isinstance(actor, dict):
                    performed_by = actor.get("name") or actor.get("id") or "Unknown User"
                elif actor:
                    performed_by = str(actor)
                
                audit_log_item = AuditLogItem(
                    id=str(item["_id"]),
                    action_type=item.get("action_type", "UNKNOWN"),
                    description=item.get("description", ""),
                    performed_by=performed_by,
                    performed_by_email=None,
                    timestamp=item.get("date_time"),
                    affected_entity=item.get("affected_entity"),
                    changes=values_changes.get("changes") if isinstance(values_changes, dict) and values_changes.get("changes") else None
                )
                recent_audit_logs.append(audit_log_item)
        except Exception as audit_error:
            print(f"Error fetching recent audit logs: {audit_error}")
            recent_audit_logs = []
        
        response_data = ActionItemResponse(
            action_item=ActionItem(**action_item),
            history=[ActionItemHistory(**h) for h in history],
            recent_activities=recent_activities,
            recent_audit_logs=recent_audit_logs
        )
        
        return BaseResponse(
            status=True,
            message="Action item retrieved successfully",
            data=response_data
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.post("/list", response_model=BaseResponse[dict])
async def get_action_items(
    request_data: GetActionItemsRequest,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get action items with filtering and pagination.
    All parameters including tenant_id are in the request body.
    """
    try:
        skip = (request_data.page - 1) * request_data.page_size
        
        # Build query with tenant validation
        query = {"tenant_id": request_data.tenant_id}
        
        if request_data.status_filter:
            query["status"] = {"$in": request_data.status_filter}
        if request_data.priority_filter:
            query["priority"] = {"$in": request_data.priority_filter}
        if request_data.assigned_to_type:
            query["assigned_to.type"] = request_data.assigned_to_type
        if request_data.assigned_to_id:
            query["assigned_to.id"] = request_data.assigned_to_id
        if request_data.trigger_source_filter:
            query["trigger.source"] = {"$in": request_data.trigger_source_filter}
        if request_data.due_date_filter:
            # Filter by exact due date (day-level precision)
            start_of_day = request_data.due_date_filter.replace(hour=0, minute=0, second=0, microsecond=0)
            end_of_day = request_data.due_date_filter.replace(hour=23, minute=59, second=59, microsecond=999999)
            query["due_date"] = {"$gte": start_of_day, "$lte": end_of_day}
        if request_data.source_filter:
            # Filter by agent ID or agent name
            agent_conditions = []
            for agent in request_data.source_filter:
                agent_conditions.append({"trigger.kpi_agent_id": agent.agent_id})
                agent_conditions.append({"trigger.kpi_agent_name": agent.agent_name})
            if agent_conditions:
                query["$or"] = agent_conditions
        
        # Get total count
        total_items = await action_items_db.count_documents(query)
        
        if total_items == 0:
            return BaseResponse(
                status=True,
                message="No action items found",
                data={
                    "records": [],
                    "total_items": 0,
                    "page": request_data.page,
                    "page_size": request_data.page_size
                }
            )
        
        # Get paginated results
        cursor = action_items_db.find(query).sort("created_at", -1).skip(skip).limit(request_data.page_size)
        action_items = await cursor.to_list(length=request_data.page_size)
        
        return BaseResponse(
            status=True,
            message="Action items retrieved successfully",
            data={
                "records": [ActionItem(**item) for item in action_items],
                "total_items": total_items,
                "page": request_data.page,
                "page_size": request_data.page_size
            }
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.post("/my-actions", response_model=BaseResponse[dict])
async def get_my_action_items(
    request_data: GetMyActionItemsRequest,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get action items assigned to a specific user.
    tenant_id and user_id are in the request body.
    """
    try:
        skip = (request_data.page - 1) * request_data.page_size
        
        # Build query for user's action items with tenant validation
        query = {
            "tenant_id": request_data.tenant_id,
            "$or": [
                {"assigned_to.type": AssignmentType.USER, "assigned_to.id": request_data.user_id},
                {"created_by": request_data.user_id}  # Include items created by the user
            ]
        }
        
        if request_data.status_filter:
            query["status"] = {"$in": request_data.status_filter}
        
        # Get total count
        total_items = await action_items_db.count_documents(query)
        
        if total_items == 0:
            return BaseResponse(
                status=True,
                message="No action items found",
                data={
                    "records": [],
                    "total_items": 0,
                    "page": request_data.page,
                    "page_size": request_data.page_size
                }
            )
        
        # Get paginated results
        cursor = action_items_db.find(query).sort("created_at", -1).skip(skip).limit(request_data.page_size)
        action_items = await cursor.to_list(length=request_data.page_size)
        
        return BaseResponse(
            status=True,
            message="My action items retrieved successfully",
            data={
                "records": [ActionItem(**item) for item in action_items],
                "total_items": total_items,
                "page": request_data.page,
                "page_size": request_data.page_size
            }
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.post("/summary", response_model=BaseResponse[ActionItemSummary])
async def get_action_items_summary(
    request_data: GetSummaryRequest,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get action items summary for dashboard.
    Includes last 10 activity items and last 10 audit logs for complete tracking.
    tenant_id is in the request body.
    """
    try:
        query = {"tenant_id": request_data.tenant_id}
        
        # Get counts by status
        total = await action_items_db.count_documents(query)
        open_count = await action_items_db.count_documents({**query, "status": ActionItemStatus.OPEN})
        in_progress_count = await action_items_db.count_documents({**query, "status": ActionItemStatus.IN_PROGRESS})
        completed_count = await action_items_db.count_documents({**query, "status": ActionItemStatus.COMPLETED})
        closed_count = await action_items_db.count_documents({**query, "status": ActionItemStatus.CLOSED})
        
        # Get counts by priority
        high_priority = await action_items_db.count_documents({**query, "priority": ActionItemPriority.HIGH})
        medium_priority = await action_items_db.count_documents({**query, "priority": ActionItemPriority.MEDIUM})
        low_priority = await action_items_db.count_documents({**query, "priority": ActionItemPriority.LOW})
        
        # Get overdue count (due_date < now and status not completed/closed)
        now = datetime.now()
        overdue_query = {
            **query,
            "due_date": {"$lt": now},
            "status": {"$nin": [ActionItemStatus.COMPLETED, ActionItemStatus.CLOSED]}
        }
        overdue_count = await action_items_db.count_documents(overdue_query)
        
        # Get last 10 activity items for recent activities
        recent_activities = []
        try:
            history_query = {"tenant_id": request_data.tenant_id}
            history_cursor = history_db.find(history_query).sort("timestamp", -1).limit(10)
            history_items = await history_cursor.to_list(length=10)
            
            for item in history_items:
                action_description = generate_action_description(item)
                
                # map action item id (human readable)
                summary_action_item_id = item.get("action_item_id")
                
                activity_item = ActivityFeedItem(
                    id=str(item["_id"]),
                    action_type=item.get("action_type", "unknown"),
                    action_description=action_description,
                    changed_by=item.get("changed_by_name") or f"User {item.get('changed_by', 'Unknown')}",
                    changed_by_email=item.get("changed_by_email"),
                    timestamp=item.get("timestamp"),
                    field_changes=item.get("field_changes"),
                    metadata=item.get("metadata"),
                    action_item_id=summary_action_item_id,
                    human_readable_id=summary_action_item_id
                )
                recent_activities.append(activity_item)
        except Exception as history_error:
            # If history fetch fails, continue without recent activities
            print(f"Error fetching recent activities: {history_error}")
            recent_activities = []
        
        # Get last 10 audit logs for action items
        recent_audit_logs = []
        try:
            audit_query = {
                "tenant_id": request_data.tenant_id,
                "affected_entity": "ActionItem"
            }
            audit_cursor = audit_db.find(audit_query).sort("date_time", -1).limit(10)
            audit_items = await audit_cursor.to_list(length=10)
            
            for item in audit_items:
                actor = item.get("actor", {}) or {}
                values_changes = item.get("values_changes", {}) or {}
                
                # Extract actor name - handle both dict and nested structures
                performed_by = "Unknown User"
                if isinstance(actor, dict):
                    performed_by = actor.get("name") or actor.get("id") or "Unknown User"
                elif actor:
                    performed_by = str(actor)
                
                audit_log_item = AuditLogItem(
                    id=str(item["_id"]),
                    action_type=item.get("action_type", "UNKNOWN"),
                    description=item.get("description", ""),
                    performed_by=performed_by,
                    performed_by_email=None,  # Audit logs don't have email in actor
                    timestamp=item.get("date_time"),
                    affected_entity=item.get("affected_entity"),
                    changes=values_changes.get("changes") if isinstance(values_changes, dict) and values_changes.get("changes") else None
                )
                recent_audit_logs.append(audit_log_item)
        except Exception as audit_error:
            # If audit log fetch fails, continue without audit logs
            print(f"Error fetching recent audit logs: {audit_error}")
            recent_audit_logs = []
        
        summary = ActionItemSummary(
            total=total,
            open=open_count,
            in_progress=in_progress_count,
            completed=completed_count,
            closed=closed_count,
            overdue=overdue_count,
            high_priority=high_priority,
            medium_priority=medium_priority,
            low_priority=low_priority,
            recent_activities=recent_activities if recent_activities else None,
            recent_audit_logs=recent_audit_logs if recent_audit_logs else None
        )
        
        return BaseResponse(
            status=True,
            message="Action items summary retrieved successfully",
            data=summary
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.put("/update/{action_item_id}", response_model=BaseResponse[ActionItem])
async def update_action_item(
    action_item_id: str,  # Human-readable ID like "A-1", "A-2", etc.
    update_data: ActionItemUpdate,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Update an action item.
    tenant_id, updated_by, and updated_by_name are in the request body.
    """
    try:
        # Get current action item with tenant validation using human-readable ID
        current_item = await action_items_db.find_one({
            "action_item_id": action_item_id,
            "tenant_id": update_data.tenant_id
        })
        
        if not current_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        # Prepare update data
        update_dict = {}
        for k, v in update_data.model_dump().items():
            if v is not None and k not in ['tenant_id', 'updated_by', 'updated_by_name']:
                update_dict[k] = v
        
        update_dict["updated_at"] = datetime.now()
        update_dict["updated_by"] = update_data.updated_by
        update_dict["updated_by_name"] = update_data.updated_by_name
        
        # Track field changes for history
        field_changes = []
        for field, new_value in update_dict.items():
            if field in current_item and current_item[field] != new_value:
                field_change = FieldChange(
                    field_name=field,
                    old_value=format_field_value(current_item[field], field),
                    new_value=format_field_value(new_value, field),
                    change_type="updated",
                    display_name=get_field_display_name(field)
                )
                field_changes.append(field_change)
        
        # Update the action item using MongoDB ObjectId
        await action_items_db.update_one(
            {"_id": current_item["_id"]},
            {"$set": update_dict}
        )
        
        # Create history entry if there are changes
        if field_changes:
            readable_id = current_item.get('action_item_id', 'Unknown')
            history_entry = create_detailed_history_entry(
                action_item_object_id=current_item["_id"],
                action_item_id=readable_id,
                action_type="updated",
                changed_by=update_data.updated_by,
                changed_by_name=update_data.updated_by_name,
                field_changes=field_changes,
                tenant_id=update_data.tenant_id
            )
            
            await history_db.insert_one(
                history_entry.model_dump(by_alias=True, exclude=["id"])
            )
        
        # Create audit log
        if field_changes:
            readable_id_for_audit = current_item.get('action_item_id', 'Unknown')
            audit_changes = [
                ChangeDetail(field=fc.field_name, previous_value=fc.old_value, new_value=fc.new_value)
                for fc in field_changes
            ]
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="UPDATE",
                description=f"Updated action item {readable_id_for_audit}: {current_item['title']}",
                changes=audit_changes,
                tenant_id=update_data.tenant_id,
                affected_entity="ActionItem",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        # Return updated action item using MongoDB ObjectId
        updated_item = await action_items_db.find_one({"_id": current_item["_id"]})
        
        return BaseResponse(
            status=True,
            message=f"Action item {current_item.get('action_item_id', 'Unknown')} updated successfully",
            data=ActionItem(**updated_item)
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.put("/update-with-files/{action_item_id}", response_model=BaseResponse[ActionItem])
async def update_action_item_with_files(
    action_item_id: str,
    tenant_id: int = Form(...),
    updated_by: int = Form(...),
    updated_by_name: str = Form(...),
    title: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    priority: Optional[str] = Form(None),
    assigned_to: Optional[str] = Form(None),  # JSON string
    due_date: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),  # JSON array as string
    files: List[UploadFile] = File(None),
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Update an action item with file attachments.
    Accepts multipart/form-data with files.
    Files are uploaded to S3 and URLs are appended to existing attachments.
    """
    try:
        # Get current action item with tenant validation using human-readable ID
        current_item = await action_items_db.find_one({
            "action_item_id": action_item_id,
            "tenant_id": tenant_id
        })
        
        if not current_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        # Upload new files to S3
        new_attachment_urls = []
        if files:
            for file in files:
                # TODO: Implement S3 upload
                # For now, we'll create a placeholder URL pattern
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                s3_url = f"https://commandwall-bucket.s3.amazonaws.com/{tenant_id}/action-items/{timestamp}_{file.filename}"
                
                # Actual S3 upload would be here:
                # s3_client.upload_fileobj(file.file, bucket, key)
                
                new_attachment_urls.append(s3_url)
        
        # Merge with existing attachments
        existing_attachments = current_item.get("attachments", [])
        all_attachments = existing_attachments + new_attachment_urls
        
        # Build update dictionary
        update_dict = {
            "updated_at": datetime.now(),
            "updated_by": updated_by,
            "updated_by_name": updated_by_name
        }
        
        if title:
            update_dict["title"] = title
        if description:
            update_dict["description"] = description
        if priority:
            update_dict["priority"] = ActionItemPriority(priority)
        if assigned_to:
            update_dict["assigned_to"] = json.loads(assigned_to)
        if due_date:
            update_dict["due_date"] = datetime.fromisoformat(due_date)
        if tags:
            update_dict["tags"] = json.loads(tags)
        if all_attachments:
            update_dict["attachments"] = all_attachments
        
        # Track field changes for history
        field_changes = {}
        for field, new_value in update_dict.items():
            if field in current_item and current_item[field] != new_value:
                field_changes[field] = {
                    "old": current_item[field],
                    "new": new_value
                }
        
        # Update the action item using MongoDB ObjectId
        await action_items_db.update_one(
            {"_id": current_item["_id"], "tenant_id": tenant_id},
            {"$set": update_dict}
        )
        
        # Create history entry
        comment_parts = []
        if field_changes:
            comment_parts.append(f"Updated fields: {', '.join(field_changes.keys())}")
        if new_attachment_urls:
            comment_parts.append(f"Added {len(new_attachment_urls)} attachment(s)")
        
        if comment_parts:
            history_entry = ActionItemHistory(
                action_item_object_id=current_item["_id"],
                action_item_id=current_item.get("action_item_id"),
                action_type="updated",
                comment=". ".join(comment_parts) + f" by {updated_by_name}",
                changed_by=updated_by,
                changed_by_name=updated_by_name,
                field_changes=field_changes,
                tenant_id=tenant_id
            )

            await history_db.insert_one(
                history_entry.model_dump(by_alias=True, exclude=["id"])
            )
        
        # Create audit log
        if field_changes or new_attachment_urls:
            action_item_id = current_item.get('action_item_id', 'Unknown')
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="UPDATE",
                description=f"Updated action item {action_item_id}: {current_item.get('title')} with {len(new_attachment_urls)} new attachment(s)",
                changes=[ChangeDetail(field=field, previous_value=changes["old"], new_value=changes["new"]) 
                        for field, changes in field_changes.items()],
                tenant_id=tenant_id,
                affected_entity="ActionItem",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        # Get updated item using MongoDB ObjectId
        updated_item = await action_items_db.find_one({"_id": current_item["_id"]})
        
        return BaseResponse(
            status=True,
            message=f"Action item {current_item.get('action_item_id', 'Unknown')} updated successfully with {len(new_attachment_urls)} new attachment(s)",
            data=ActionItem(**updated_item)
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.put("/update/{action_item_id}/status", response_model=BaseResponse[ActionItem])
async def update_action_item_status(
    action_item_id: str,  # Human-readable ID like "A-1", "A-2", etc.
    status_update: ActionItemStatusUpdate,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Update action item status with history tracking.
    tenant_id, updated_by, and updated_by_name are in the request body.
    """
    try:
        # Get current action item with tenant validation using human-readable ID
        current_item = await action_items_db.find_one({
            "action_item_id": action_item_id,
            "tenant_id": status_update.tenant_id
        })
        
        if not current_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        old_status = current_item["status"]
        new_status = status_update.status
        
        # Prepare update data
        update_dict = {
            "status": new_status,
            "updated_at": datetime.now(),
            "updated_by": status_update.updated_by,
            "updated_by_name": status_update.updated_by_name
        }
        
        # Set completion/closure timestamps
        if new_status == ActionItemStatus.COMPLETED:
            update_dict["completed_at"] = datetime.now()
        elif new_status == ActionItemStatus.CLOSED:
            update_dict["closed_at"] = datetime.now()
        
        # Update the action item using MongoDB ObjectId
        await action_items_db.update_one(
            {"_id": current_item["_id"]},
            {"$set": update_dict}
        )
        
        # Create history entry with metadata
        history_entry = create_detailed_history_entry(
            action_item_object_id=current_item["_id"],
            action_item_id=action_item_id,
            action_type="status_changed",
            changed_by=status_update.updated_by,
            changed_by_name=status_update.updated_by_name,
            comment=status_update.comment or f"Status changed from {old_status} to {new_status}",
            metadata={
                "old_status": old_status,
                "new_status": new_status,
                "status_change": f"{old_status} -> {new_status}"
            },
            field_changes=[
                FieldChange(
                    field_name="status",
                    old_value=old_status,
                    new_value=new_status,
                    change_type="updated",
                    display_name="Status"
                )
            ],
            tenant_id=status_update.tenant_id
        )
        
        # Set status_change field for backward compatibility
        # Use exclude_none=False to ensure metadata is included even if it's a dict
        history_dict = history_entry.model_dump(by_alias=True, exclude=["id"], exclude_none=False)
        history_dict["status_change"] = f"{old_status} -> {new_status}"
        
        # Ensure metadata is explicitly included
        if history_entry.metadata:
            history_dict["metadata"] = history_entry.metadata
        
        await history_db.insert_one(history_dict)
        
        # Create audit log
        action_item_id = current_item.get('action_item_id', 'Unknown')
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="STATUS_UPDATE",
            description=f"Status changed from {old_status} to {new_status} for action item {action_item_id}: {current_item['title']}",
            changes=[ChangeDetail(field="status", previous_value=old_status, new_value=new_status)],
            tenant_id=status_update.tenant_id,
            affected_entity="ActionItem",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        # Return updated action item using MongoDB ObjectId
        updated_item = await action_items_db.find_one({"_id": current_item["_id"]})
        
        return BaseResponse(
            status=True,
            message=f"Action item {action_item_id} status updated successfully",
            data=ActionItem(**updated_item)
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.post("/add-comment/{action_item_id}", response_model=BaseResponse[ActionItemHistory])
async def add_action_item_comment(
    action_item_id: str,  # Human-readable ID like "A-1", "A-2", etc.
    comment_data: ActionItemComment,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Add a comment to an action item.
    Uses human-readable ID (e.g., "A-1") in the path.
    tenant_id, added_by, and added_by_name are in the request body.
    """
    try:
        # Verify action item exists with tenant validation using human-readable ID
        action_item = await action_items_db.find_one({
            "action_item_id": action_item_id,
            "tenant_id": comment_data.tenant_id
        })
        
        if not action_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        # Create history entry for comment using helper function for consistency
        history_entry = create_detailed_history_entry(
            action_item_object_id=action_item["_id"],  # MongoDB ObjectId
            action_item_id=action_item_id,  # Human-readable ID
            action_type="commented",
            changed_by=comment_data.added_by,
            changed_by_name=comment_data.added_by_name,
            comment=comment_data.comment,
            metadata={"comment": comment_data.comment},  # Store comment in metadata for activity feed
            tenant_id=comment_data.tenant_id
        )
        
        # Ensure metadata is explicitly included when saving
        history_dict = history_entry.model_dump(by_alias=True, exclude=["id"], exclude_none=False)
        if history_entry.metadata:
            history_dict["metadata"] = history_entry.metadata
        
        result = await history_db.insert_one(history_dict)
        
        # Update action item timestamp
        await action_items_db.update_one(
            {"_id": action_item["_id"]},
            {"$set": {"updated_at": datetime.now()}}
        )

        # Create audit log for comment
        try:
            readable_id_for_audit = action_item.get('action_item_id', action_item_id)
            comment_preview = (comment_data.comment or "").strip()
            if len(comment_preview) > 100:
                comment_preview = comment_preview[:100] + "..."
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="COMMENT",
                description=f"Added comment to action item {readable_id_for_audit}: {comment_preview}",
                changes=[ChangeDetail(field="comment", new_value=comment_preview)],
                tenant_id=comment_data.tenant_id,
                affected_entity="ActionItem",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        except Exception as _:
            # Do not block comment creation if audit logging fails
            pass
        
        # Return created comment
        created_comment = await history_db.find_one({"_id": result.inserted_id})
        
        return BaseResponse(
            status=True,
            message="Comment added successfully",
            data=ActionItemHistory(**created_comment)
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


@router.post("/delete", response_model=BaseResponse)
async def delete_action_item(
    request_data: DeleteActionItemRequest,
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Delete an action item and its history.
    tenant_id, action_item_id, deleted_by, and deleted_by_name are in the request body.
    """
    try:
        # Get action item before deletion with tenant validation using human-readable ID
        action_item = await action_items_db.find_one({
            "action_item_id": request_data.action_item_id,
            "tenant_id": request_data.tenant_id
        })
        
        if not action_item:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(status=False, message="Action item not found", data=None).model_dump()
            )
        
        # Delete action item using MongoDB ObjectId
        await action_items_db.delete_one({"_id": action_item["_id"]})
        
        # Delete associated history using MongoDB ObjectId
        await history_db.delete_many({"action_item_object_id": action_item["_id"]})
        
        # Create audit log
        action_item_id = action_item.get('action_item_id', 'Unknown')
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="DELETE",
            description=f"Deleted action item {action_item_id}: {action_item['title']}",
            changes=[ChangeDetail(field="title", previous_value=action_item['title'])],
            tenant_id=request_data.tenant_id,
            affected_entity="ActionItem",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        
        return BaseResponse(
            status=True,
            message=f"Action item {action_item_id} deleted successfully",
            data=None
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


# Request model for activity feed
class GetActivityFeedRequest(BaseModel):
    """Request model for getting activity feed"""
    tenant_id: int
    action_item_id: Optional[str] = None  # If provided, get activity for specific action item (human-readable ID)
    page: int = 1
    page_size: int = 20
    action_types: Optional[List[str]] = None  # Filter by action types


@router.post("/activity-feed", response_model=BaseResponse[ActivityFeedResponse])
async def get_activity_feed(
    request_data: GetActivityFeedRequest,
    history_db: AsyncIOMotorCollection = Depends(get_action_item_history_collection),
    action_items_db: AsyncIOMotorCollection = Depends(get_action_items_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get detailed activity feed for action items.
    Shows comprehensive activity tracking with field-level changes.
    """
    try:
        # Build query
        query = {"tenant_id": request_data.tenant_id}
        
        if request_data.action_item_id:
            # Find the MongoDB ObjectId for the human-readable action_item_id
            action_item = await action_items_db.find_one({
                "action_item_id": request_data.action_item_id,
                "tenant_id": request_data.tenant_id
            })
            if action_item:
                query["action_item_object_id"] = action_item["_id"]
            else:
                # If action item not found, return empty results
                return BaseResponse(
                    status=True,
                    message="Activity feed retrieved successfully",
                    data=ActivityFeedResponse(
                        activities=[],
                        total_count=0,
                        page=request_data.page,
                        page_size=request_data.page_size,
                        has_more=False
                    )
                )
            
        if request_data.action_types:
            query["action_type"] = {"$in": request_data.action_types}
        
        # Calculate pagination
        skip = (request_data.page - 1) * request_data.page_size
        
        # Get total count
        total_count = await history_db.count_documents(query)
        
        # Get paginated results
        cursor = history_db.find(query).sort("timestamp", -1).skip(skip).limit(request_data.page_size)
        history_items = await cursor.to_list(length=request_data.page_size)
        
        # Convert to activity feed items
        activities = []
        for item in history_items:
            # Generate action description
            action_description = generate_action_description(item)
            
            activity_item = ActivityFeedItem(
                id=str(item["_id"]),
                action_type=item["action_type"],
                action_description=action_description,
                changed_by=item["changed_by_name"] or f"User {item['changed_by']}",
                changed_by_email=item.get("changed_by_email"),
                timestamp=item["timestamp"],
                field_changes=item.get("field_changes"),
                metadata=item.get("metadata"),
                action_item_id=item.get("action_item_id")
            )
            activities.append(activity_item)
        
        # Calculate pagination info
        has_more = (skip + request_data.page_size) < total_count
        
        response = ActivityFeedResponse(
            activities=activities,
            total_count=total_count,
            page=request_data.page,
            page_size=request_data.page_size,
            has_more=has_more
        )
        
        return BaseResponse(
            status=True,
            message="Activity feed retrieved successfully",
            data=response
        )
        
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump()
        )


def generate_action_description(history_item: dict) -> str:
    """
    Generate human-readable action description from history item.
    """
    action_type = history_item.get("action_type", "unknown")
    changed_by_name = history_item.get("changed_by_name", "Unknown User")
    action_item_id = history_item.get("action_item_id", "")
    
    if action_type == "created":
        return f"{changed_by_name} created action item {action_item_id}"
    
    elif action_type == "updated":
        field_changes = history_item.get("field_changes", [])
        if field_changes:
            changed_fields = [change.get("display_name", change.get("field_name", "")) for change in field_changes]
            return f"{changed_by_name} updated {', '.join(changed_fields)} for action item {action_item_id}"
        return f"{changed_by_name} updated action item {action_item_id}"
    
    elif action_type == "status_changed":
        # Try to get status change from metadata first, then fall back to status_change field
        metadata = history_item.get("metadata", {})
        if metadata and isinstance(metadata, dict):
            status_change = metadata.get("status_change") or history_item.get("status_change", "")
        else:
            status_change = history_item.get("status_change", "")
        return f"{changed_by_name} changed status to {status_change} for action item {action_item_id}"
    
    elif action_type == "commented":
        return f"{changed_by_name} added a comment to action item {action_item_id}"
    
    elif action_type == "assigned":
        return f"{changed_by_name} assigned action item {action_item_id}"
    
    elif action_type == "file_attached":
        metadata = history_item.get("metadata", {})
        file_count = metadata.get("file_count", 0)
        return f"{changed_by_name} attached {file_count} file(s) to action item {action_item_id}"
    
    elif action_type == "deleted":
        return f"{changed_by_name} deleted action item {action_item_id}"
    
    else:
        return f"{changed_by_name} performed {action_type} on action item {action_item_id}"
