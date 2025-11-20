from typing import Optional, List
from pydantic import BaseModel
from src.models.base import BaseMongoModel
from src.models.user_auth import User, TenantRole
from src.utils.utils import HierarchyNode


class TimeRestrictions(BaseModel):
    start_datetime: Optional[str] = None
    end_datetime: Optional[str] = None
    # display_string: Optional[str] = None
class Entity(BaseModel):
    id:int
    name:str
    type:str
class OverrideRule(BaseModel):
    entities: Entity
    users: List[User]

class ModulePermission(BaseModel):
    module_name: str
    view_permission: Optional[bool] = None
    edit_permission: Optional[bool] = None
    configure_permission: Optional[bool] = None
    admin_permission: Optional[bool] = None

class ModuleRole(BaseModel):
    role_name: str
    role_description: Optional[str] = None


class Children4(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    isSelected: Optional[bool] = None


class Children2(BaseModel):
    children3: list[Children4]

class EntityNode(BaseModel):
    children1: list[Children2]


class AccessControlBase(BaseMongoModel):
    tenant_id: int
    role: ModuleRole
    entity_mapping: List[HierarchyNode]
    permissions: List[ModulePermission]
    time_restrictions: Optional[TimeRestrictions] = None
    override_enabled: Optional[bool] = None
    # audit_trail_logging: Optional[bool] = None
    override_rules: List[OverrideRule]


class AccessControlCreate(BaseModel):
    tenant_id: int

    role: ModuleRole
    entity_mapping: List[HierarchyNode]
    permissions: List[ModulePermission]
    time_restrictions: Optional[TimeRestrictions] = None
    # audit_trail_logging: Optional[bool] = None
    override_enabled: Optional[bool] = None
    override_rules: List[OverrideRule]


class AccessControlUpdate(BaseModel):

    role: Optional[ModuleRole] = None
    entity_mapping: Optional[List[HierarchyNode]] = None
    permissions: Optional[list[ModulePermission]] = None
    time_restrictions: Optional[TimeRestrictions] = None
    override_enabled: Optional[bool] = None
    # audit_trail_logging: Optional[bool] = None
    override_rules: Optional[List[OverrideRule]] = None
