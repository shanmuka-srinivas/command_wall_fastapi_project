from typing import Optional, List, Union, Any, ForwardRef
from pydantic import BaseModel, Field
from src.models.base import BaseMongoModel, PyObjectId
from datetime import datetime
from enum import Enum


class ActionItemPriority(str, Enum):
    """Priority levels for action items"""
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class ActionItemStatus(str, Enum):
    """Status values for action items"""
    OPEN = "Open"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    CLOSED = "Closed"


class TriggerSource(str, Enum):
    """Source that triggered the action item"""
    KPI = "KPI"
    AGENT = "Agent"
    MANUAL = "Manual"


class TriggerObject(BaseModel):
    """Comprehensive trigger information for action items"""
    source: TriggerSource  # KPI, Agent, or Manual
    kpi_id: Optional[PyObjectId] = None  # ID of the KPI that triggered this
    kpi_name: Optional[str] = None  # Name of the KPI
    kpi_agent_id: Optional[PyObjectId] = None  # ID of the Agent that triggered this
    kpi_agent_name: Optional[str] = None  # Name of the Agent
    trigger_reason: Optional[str] = None  # Additional context about why it was triggered
    trigger_timestamp: Optional[datetime] = None  # When the trigger occurred


class AssignmentType(str, Enum):
    """Type of assignment for action items"""
    USER = "User"
    ROLE = "Role"
    DEPARTMENT = "Department"


class Assignment(BaseModel):
    """Assignment details for action items"""
    type: AssignmentType
    id: Union[int, str]  # User ID, Role ID, or Department ID
    name: str  # Display name for the assignee


class FieldChange(BaseModel):
    """Detailed field change information"""
    field_name: str
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    change_type: str  # "created", "updated", "deleted"
    display_name: Optional[str] = None  # Human-readable field name


class ActionItemHistory(BaseMongoModel):
    """History/audit trail for action items"""
    action_item_object_id: PyObjectId  # MongoDB ObjectId of the action item
    action_item_id: Optional[str] = None  # Human-readable ID for easy reference
    action_type: str  # "created", "updated", "status_changed", "commented", "assigned", "file_attached", "deleted"
    status_change: Optional[str] = None  # Previous status -> New status
    comment: Optional[str] = None
    changed_by: int  # User ID
    changed_by_name: Optional[str] = None
    changed_by_email: Optional[str] = None  # User email for display
    timestamp: datetime = Field(default_factory=datetime.now)
    field_changes: Optional[List[FieldChange]] = None  # Detailed field changes
    metadata: Optional[dict] = None  # Additional context (file names, attachment count, etc.)
    tenant_id: int  # For tenant isolation


class ActionItem(BaseMongoModel):
    """Main action item model"""
    title: str
    description: str
    priority: ActionItemPriority
    status: ActionItemStatus = ActionItemStatus.OPEN
    due_date: Optional[datetime] = None
    trigger: Optional[TriggerObject] = None  # Made optional for backward compatibility
    assigned_to: Assignment
    created_by: int  # User ID
    created_by_name: Optional[str] = None
    updated_by: Optional[int] = None  # User ID of last updater
    updated_by_name: Optional[str] = None  # Name of last updater
    action_item_id: Optional[str] = None  # Human-readable ID format: A-<number>
    tenant_id: int
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    attachments: Optional[List[str]] = None  # File paths or URLs
    tags: Optional[List[str]] = None


# Request/Response Models
class ActionItemCreate(BaseModel):
    """Model for creating action items"""
    tenant_id: int
    title: str
    description: str
    priority: ActionItemPriority
    due_date: Optional[datetime] = None
    trigger: Optional[TriggerObject] = None  # Made optional for backward compatibility
    assigned_to: Assignment
    created_by: int
    created_by_name: str
    attachments: Optional[List[str]] = None  # Array of file URLs or paths
    tags: Optional[List[str]] = None


class ActionItemUpdate(BaseModel):
    """Model for updating action items"""
    tenant_id: int
    updated_by: int
    updated_by_name: str
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[ActionItemPriority] = None
    status: Optional[ActionItemStatus] = None
    due_date: Optional[datetime] = None
    trigger: Optional[TriggerObject] = None  # Comprehensive trigger information
    assigned_to: Optional[Assignment] = None
    attachments: Optional[List[str]] = None  # Array of file URLs or paths
    tags: Optional[List[str]] = None


class ActionItemStatusUpdate(BaseModel):
    """Model for updating action item status"""
    tenant_id: int
    updated_by: int
    updated_by_name: str
    status: ActionItemStatus
    comment: Optional[str] = None


class ActionItemComment(BaseModel):
    """Model for adding comments to action items"""
    tenant_id: int
    added_by: int
    added_by_name: str
    comment: str


class ActionItemResponse(BaseModel):
    """Response model for action items with history"""
    action_item: ActionItem
    history: List[ActionItemHistory]
    recent_activities: Optional[List["ActivityFeedItem"]] = None  # Last 10 activity items for this specific action item
    recent_audit_logs: Optional[List["AuditLogItem"]] = None  # Last 10 audit logs for this specific action item


class ActivityFeedItem(BaseModel):
    """Individual activity item for the activity feed"""
    id: str  # History item ID
    action_type: str
    action_description: str  # Human-readable description
    changed_by: str  # User name
    changed_by_email: Optional[str] = None
    timestamp: datetime
    field_changes: Optional[List[FieldChange]] = None
    metadata: Optional[dict] = None
    action_item_id: Optional[str] = None  # Human-readable action item id like A-1
    human_readable_id: Optional[str] = None


class AuditLogItem(BaseModel):
    """Individual audit log item for the summary"""
    id: str  # Audit log ID
    action_type: str  # Action type (CREATE, UPDATE, DELETE, etc.)
    description: str  # Description of the audit event
    performed_by: str  # User who performed the action
    performed_by_email: Optional[str] = None
    timestamp: datetime  # When the audit event occurred
    affected_entity: Optional[str] = None  # Entity type (ActionItem, etc.)
    changes: Optional[List[dict]] = None  # Detailed changes
    

class ActionItemSummary(BaseModel):
    """Summary model for action item dashboards"""
    total: int
    open: int
    in_progress: int
    completed: int
    closed: int
    overdue: int
    high_priority: int
    medium_priority: int
    low_priority: int
    recent_activities: Optional[List["ActivityFeedItem"]] = None  # Last 10 activity items
    recent_audit_logs: Optional[List["AuditLogItem"]] = None  # Last 10 audit logs


class ActivityFeedResponse(BaseModel):
    """Response model for activity feed"""
    activities: List[ActivityFeedItem]
    total_count: int
    page: int
    page_size: int
    has_more: bool
