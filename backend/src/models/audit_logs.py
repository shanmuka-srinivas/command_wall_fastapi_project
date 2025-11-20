from typing import Optional, List, Any
from pydantic import BaseModel, Field
from src.models.base import BaseMongoModel
from datetime import datetime


class ChangeDetail(BaseModel):
    field: str
    previous_value: Optional[Any] = None
    new_value: Optional[Any] = None


class ValuesChangesDetails(BaseModel):
    changes: List[ChangeDetail]

class AuditActor(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    role: Optional[str] = None

class AuditLogs(BaseMongoModel):
    tenant_id: int
    date_time: datetime = Field(default_factory=datetime.now)
    actor: AuditActor
    action_type: Optional[str] = None
    affected_entity: Optional[str] = None
    description: Optional[str] = None
    values_changes: Optional[ValuesChangesDetails] = None

class CreateAuditLog(BaseModel):
    tenant_id: int
    date_time: datetime = Field(default_factory=datetime.now)
    actor: AuditActor
    action_type: Optional[str] = None
    affected_entity: Optional[str] = None
    description: Optional[str] = None
    values_changes: Optional[ValuesChangesDetails] = None
