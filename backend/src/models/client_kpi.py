from datetime import datetime, timezone
from typing import Optional, List
from pydantic import field_validator
from pydantic import BaseModel, Field

from src.models.base import PyObjectId, BaseMongoModel
from src.models.super_kpi import SuperKPI, KPIConfig
from src.utils.utils import Status, AlertEscalationLogic, OwnershipVisibility, KPILinkage, AgentConfig


class ClientKPI(SuperKPI):
    """
    Represents a client-specific instance of a KPI.

    It inherits all properties from the SuperKPI (the template) and adds
    client-specific information, a data source, and a reference back to the
    original SuperKPI template.
    """
    super_kpi_id: Optional[PyObjectId] = None
    code:Optional[str] = None
    datasource: Optional[str] = None  # Optional data source for the client-specific KPI
    status: Status = Status.DRAFT
    is_active: bool = False  # Indicates if the KPI is currently active
    alert_escalation_logic: Optional[AlertEscalationLogic] = None
    ownership_visibility: Optional[OwnershipVisibility] = None
    kpi_linkage: Optional[KPILinkage] = None
    agent_config: Optional[AgentConfig] = None

    class Config(SuperKPI.Config):
        """
        Inherits config from SuperKPI. You can add overrides here if needed.
        """
        pass

class ClientKPIPack(BaseModel):
    kpi_pack_id: PyObjectId
    name: str
    description: str
    image_url: str
    sector:str
    linked_kpis: List[ClientKPI] = ()

class ClientLinkedKPIs(BaseMongoModel):
    """
    Represents a collection of client-specific KPIs.
    This model is used to link client IDs with their respective KPIs.
    """
    client_id: Optional[int] = None
    kpi_packs: List[ClientKPIPack] = ()
    created_at: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: Optional[datetime] = Field(default_factory=lambda: datetime.now(timezone.utc))


class ClientImportCreate(BaseModel):
    """
    Request model for importing client-specific KPIs.
    This model is used to create a new client import instance.
    """
    client_id: int
    kpi_pack_id: PyObjectId
    imported_kpi_ids: List[PyObjectId] = ()  # List of KPI IDs to link with the client
    datasource: Optional[str] = None  # Optional data source for the import
  

class ClientKPICreate(BaseModel):
    """
    Request model for creating a client-specific KPI instance.
    """
    name: str
    code: Optional[str] = None
    description: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = ()
    client_pack_id: Optional[int] = None
    calculation_logic: Optional[str] = None

    # Client-specific fields
    super_kpi_id: Optional[PyObjectId] = None
    datasource: Optional[str] = None
    kpi_threshold_config: Optional[KPIConfig] = None
    alert_escalation_logic: Optional[AlertEscalationLogic] = None
    ownership_visibility: Optional[OwnershipVisibility] = None
    kpi_linkage: Optional[KPILinkage] = None
    agent_config: Optional[AgentConfig] = None
    status: Optional[Status] = Status.DRAFT


class ClientKPIUpdate(BaseModel):
    """
    Request model for updating a client-specific KPI instance.
    All fields are optional; only provided fields will be updated.
    """
    name: Optional[str] = None
    description: Optional[str] = None
    code: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    calculation_logic: Optional[str] = None
    kpi_threshold_config: Optional[KPIConfig] = None
    alert_escalation_logic: Optional[AlertEscalationLogic] = None
    ownership_visibility: Optional[OwnershipVisibility] = None
    kpi_linkage: Optional[KPILinkage] = None
    agent_config: Optional[AgentConfig] = None
    status: Optional[Status] = Status.DRAFT
    is_active: Optional[bool] = None  # Optional field to mark the KPI as active/inactive

    # Client-specific fields
    datasource: Optional[str] = None

    @field_validator('calculation_logic', mode='before')
    @classmethod
    def ensure_calculation_logic_is_string(cls, v):
        if isinstance(v, dict):
            raise ValueError('calculation_logic must be a JSON string, not an object')
        if not isinstance(v, str) and v is not None:
            raise ValueError('calculation_logic must be a string or null')
        return v

