# from datetime import datetime, timezone
# from enum import Enum
# from typing import Optional, Dict, List
# from uuid import UUID
# from pydantic import BaseModel, Field
# from src.models.base import BaseMongoModel, PyObjectId  # Assuming this is your base model
#
#
# class Range(BaseModel):
#     """Defines a min/max range for thresholds."""
#     min: Optional[float] = None
#     max: Optional[float] = None
#
# class AlertSeverity(str,Enum):
#     """Enumeration for alert severity levels."""
#     CRITICAL = "critical"
#     HIGH = "high"
#     MEDIUM = "medium"
#     LOW = "low"
#     INFO = "info"
#     WARNING = "warning"
#
# class UserData(BaseModel):
#     """Model for user data, used in KPI overrides."""
#     user_id: UUID
#     username: str
#     emp_id:int
#     avatar: Optional[str] = None
#     role_name: Optional[str] = None
#     email: Optional[str] = None
#
# class RoleData(BaseModel):
#     """Model for role data, used in KPI overrides."""
#     role_id: int
#     role_name: str
#
# class AlertRule(BaseModel):
#     """Defines the logic for triggering an alert."""
#     deviation_percent: Optional[float] = None
#     upper_bound: Optional[float] = None
#     lower_bound: Optional[float] = None
#     alert_severity: AlertSeverity = AlertSeverity.INFO
#
#
# class KPIConfig(BaseModel):
#     """A reusable model for KPI configuration (target and thresholds)."""
#     target_value: float
#     red_range: Range
#     yellow_range: Range
#     green_range: Range
#     alert_rule: AlertRule
#     allow_override: bool = False  # Whether this KPI can be overridden by an entity-specific configuration
#     override_audit_note: Optional[str] = None  # Optional note for override audit purposes
#
# class KPIOverride(KPIConfig):
#     """
#     Model for an entity-specific override.
#     This represents the "kpi_inheritance" concept.
#     """
#     entity_id: UUID
#     approval_required: bool = True
#     approved: bool = False  # Default to not approved
#     last_updated_by: UUID
#     last_updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
#
#
# class KPICreate(BaseModel):
#     """Model for creating a new KPI template with its base configuration."""
#     entity_id: UUID
#     name: str
#     roles: Optional[List[RoleData]] = None  # Optional roles associated with the KPI
#     description: Optional[str] = None
#     unit: Optional[str] = None
#     sector: Optional[str] = None
#     frequency: Optional[str] = None
#     category: Optional[str] = None
#     tags: List[str] = ()
#     client_pack_id: Optional[int] = None
#     calculation_logic: Optional[str] = None
#     data_source: Optional[str] = None
#     dimensions: Optional[Dict[str, str]] = None
#     user_data: Optional[List[UserData]] = None
#     kpi_threshold_config: KPIConfig
#
#
# class KPIUpdate(BaseModel):
#     """Model for updating the base details of a KPI template."""
#     name: str
#     roles: Optional[List[RoleData]] = None  # Optional roles associated with the KPI
#     description: Optional[str] = None
#     unit: Optional[str] = None
#     frequency: Optional[str] = None
#     category: Optional[str] = None
#     tags: List[str] = ()
#     client_pack_id: Optional[int] = None
#     calculation_logic: Optional[str] = None
#     data_source: Optional[str] = None
#     dimensions: Optional[Dict[str, str]] = None
#     user_data: Optional[List[UserData]] = None
#     # Allow updating the base configuration as well
#     kpi_threshold_config: Optional[KPIConfig] = None
#
#
#
# class KPI(BaseMongoModel):
#     """
#     The full KPI model representing a document in the database.
#     It includes the base template info and a list of all overrides.
#     """
#     name: str
#     description: Optional[str] = None
#     unit: Optional[str] = None
#     frequency: Optional[str] = None
#     sector: Optional[str] = None
#     category: Optional[str] = None
#     tags: List[str] = ()
#     client_pack_id: Optional[int] = None  # Optional client pack type
#     calculation_logic: Optional[str] = None
#     data_source: Optional[str] = None
#     user_data: Optional[List[UserData]] = None  # Optional user data for the KPI
#     roles: Optional[List[RoleData]] = None  # Optional roles associated with the KPI
#     entity_id: UUID
#     dimensions: Optional[Dict[str, str]] = None
#
#     kpi_threshold_config: KPIConfig
#
#     overrides: List[KPIOverride] = ()
#
#     created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
#     updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
#
# class SuperKPI(BaseMongoModel):
#     """
#     The full KPI model representing a document in the database.
#     It includes the base template info and a list of all overrides.
#     """
#     name: str
#     description: Optional[str] = None
#     unit: Optional[str] = None
#     frequency: Optional[str] = None
#     sector: Optional[str] = None
#     category: Optional[str] = None
#     tags: List[str] = ()
#     client_pack_id: Optional[int] = None
#     calculation_logic: Optional[str] = None
#     kpi_threshold_config: KPIConfig
#     created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
#     updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
#
# class KPIsResponseData(BaseModel):
#     kpis: List[KPI]
#     total_entries: int
#
# class KPIImport(KPI):
#     is_imported: bool = False  # Indicates if the KPI is imported from a pack