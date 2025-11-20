from datetime import timezone, datetime
from enum import Enum
from typing import Optional, List, Set
from pydantic import Field, BaseModel
from src.models.base import BaseMongoModel, PyObjectId

class Agent(str, Enum):
    MONITORING_AGENT="monitoring_agent"
    ANOMALY_AGENT="anomaly_agent"
    RCA_AGENT="rca_agent"

class AgentStatus(str,Enum):
    """Enumeration for agent status."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"

class AgentFrequency(str, Enum):
    HOURLY = "Hourly"
    DAILY = "Daily"
    WEEKLY = "Weekly"
    MONTHLY = "Monthly"


class OutputChannel(str, Enum):
    EXECUTIVE_SUMMARY = "Executive summary"
    ALERT_FEED = "Alert feed"
    CO_PILOT = "Co-pilot"
    DASHBOARD_WIDGET = "Dashboard widget"


class NotificationChannel(str, Enum):
    EMAIL = "Email"
    SLACK = "Slack"
    WHATSAPP = "WhatsApp"
    TEAMS = "Teams"



class LoggingLevel(str, Enum):
    FULL = "Full"
    BASIC = "Basic"
    NONE = "None"


class RetryPolicy(str, Enum):
    NO_RETRY = "no retry"
    RETRY_ONCE = "retry once"
    RETRY_TWICE = "retry twice"


class OutputConfiguration(BaseModel):
    output_channels: Optional[List[OutputChannel]] = Field(default_factory=list)
    notification_channels: Optional[List[NotificationChannel]] = Field(default_factory=list)
    # show_in_action_feed: bool = False
    # include_in_executive_snapshot: bool = False
    # logging_level: LoggingLevel = Field(default=LoggingLevel.FULL)



# class ExecutionControls(BaseModel):
#     test_mode: bool = Field(default=False, description="Allows a dry run without executing actions.")
#     circuit_breaker: bool = Field(default=True, description="Prevent cascading failures on repeated errors.")
#     auto_healing: bool = Field(default=True, description="Reset to a default state if the agent gets stuck.")
#     retry_policy: RetryPolicy = Field(default=RetryPolicy.NO_RETRY)


# class OutputConfig(BaseModel):
#     output_channel: Optional[list[str]] = None  # e.g., "database", "file", "API"
#     notificatioin_channel: Optional[list[str]] = None  # e.g., "email", "SMS", "slack"
#     logging_level: Optional[str] = None  # e.g., "info", "debug", "error"
#     show_in_action_feed: Optional[bool] = None
#     include_in_executive_snapshot: Optional[bool] = None

class ClientAgentUpdate(BaseModel):
    name: Optional[str] = None
    display_name: Optional[str] = None
    description: Optional[str] = None
    status: Optional[AgentStatus] = None
    linked_kpi_ids: Optional[List[PyObjectId]] = None
    agent_frequency: Optional[str] = None  # e.g., "daily", "weekly"
    output_config: Optional[OutputConfiguration] = None
    # execution_controls: Optional[ExecutionControls] = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ClientAgentConfig(BaseMongoModel):
    tenant_id: int = None
    name: str
    display_name: str
    description: str
    status: AgentStatus
    linked_kpi_ids: List[PyObjectId] = Field(default_factory=list)

    agent_frequency: Optional[str] = None  # e.g., "daily", "weekly"
    output_config: Optional[OutputConfiguration] = None
    # execution_controls: Optional[ExecutionControls] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AgentStatusResponse(BaseModel):
    agents_configured: int
    agents_running_status: int
    last_triggered: Optional[datetime] = None
    agents_error_state: int

class KPIAgent(BaseMongoModel):
    """
    Represents a monitoring agent that processes KPI data and logs it.

    Attributes:
        name (str): The name of the agent.
        display_name (str): A user-friendly display name for the agent.
        description (str): A brief description of what the agent does.
        status (str): The current status of the agent (e.g., "active", "inactive").
    """
    name: str
    display_name: str
    description: str
    status: AgentStatus
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
