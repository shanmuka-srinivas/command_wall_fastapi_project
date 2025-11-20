from datetime import datetime, timezone
from enum import Enum
from typing import Optional, Dict, List
from uuid import UUID
from pydantic import BaseModel, Field
from src.models.base import BaseMongoModel, PyObjectId  # Assuming this is your base model


class Range(BaseModel):
    """Defines a min/max range for thresholds."""
    min: Optional[float] = None
    max: Optional[float] = None

class AlertSeverity(str,Enum):
    """Enumeration for alert severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"
    WARNING = "warning"

class UserData(BaseModel):
    """Model for user data, used in SuperKPI overrides."""
    user_id: UUID
    username: str
    emp_id:int
    avatar: Optional[str] = None
    role_name: Optional[str] = None
    email: Optional[str] = None

class RoleData(BaseModel):
    """Model for role data, used in SuperKPI overrides."""
    role_id: int
    role_name: str

class AlertRule(BaseModel):
    """Defines the logic for triggering an alert."""
    deviation_percent: Optional[float] = None
    upper_bound: Optional[float] = None
    lower_bound: Optional[float] = None
    alert_severity: AlertSeverity = AlertSeverity.INFO


class KPIConfig(BaseModel):
    """A reusable model for SuperKPI configuration (target and thresholds)."""
    target_value: float
    red_range: Range
    yellow_range: Range
    green_range: Range
    allow_override: bool = False  # Whether this SuperKPI can be overridden by an entity-specific configuration
    override_audit_note: Optional[str] = None  # Optional note for override audit purposes


class SuperKPICreate(BaseModel):
    """
    Model for creating a new SuperKPI entry.
    """
    name: str
    description: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = []
    client_pack_id: Optional[int] = None
    calculation_logic: Optional[str] = None
    kpi_threshold_config: KPIConfig  # forward ref if needed


class SuperKPIUpdate(BaseModel):
    """
    Model for updating an existing SuperKPI entry.
    All fields are optional to allow partial updates.
    """
    name: Optional[str] = None
    description: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    client_pack_id: Optional[int] = None
    calculation_logic: Optional[str] = None
    kpi_threshold_config: Optional[KPIConfig] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))



class SuperKPI(BaseMongoModel):
    """
    The full KPI model representing a document in the database.
    It includes the base template info and a list of all overrides.
    """
    name: str
    description: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = ()
    client_pack_id: Optional[int] = None
    calculation_logic: Optional[str] = None
    kpi_threshold_config: KPIConfig
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SuperKPIsResponseData(BaseModel):
    kpis: List[SuperKPI]
    total_entries: int

class SuperKPIImport(SuperKPI):
    is_imported: bool = False  # Indicates if the SuperKPI is imported from a pack