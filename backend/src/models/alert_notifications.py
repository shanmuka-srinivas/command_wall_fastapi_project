
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field

from src.models.agents import NotificationChannel
from src.models.base import BaseMongoModel, PyObjectId
from src.models.super_kpi import AlertSeverity
from src.models.user_auth import TenantRole, User
from src.utils.utils import TriggerRule, EscalationRule, Status, AlertEscalationLogic, MessageTemplate, AgentConfig


class TriggerType(str, Enum):
    """Enumeration for the different types of alert triggers."""
    THRESHOLD_BREACH = "Threshold breach"
    ANOMALY_DETECTED = "Anomaly detected"
    AGENT_RECOMMENDATION = "Agent recommendation"
    MANUAL = "Manual"
# Applies To	Selector	Select one or multiple: KPI(s), Entity(s), Role(s), Specific User(s)	Qs:- how to select and mange in backend



class AlertNotificationBase(BaseModel):
    kpi_id: PyObjectId
    name: str
    description: Optional[str] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    sector: Optional[str] = None
    category: Optional[str] = None
    tags: List[str] = ()
    alert_escalation_logic: Optional[AlertEscalationLogic] = None
    agent_config: Optional[AgentConfig] = None
    status: Status = Status.INACTIVE

class AlertNotificationUpdate(BaseModel):
    message_template: Optional[MessageTemplate] = None


class NotificationFrequency(str, Enum):
    """Enumeration for the different types of notification frequencies."""
    ONCE_PER_ALERT = "Once per alert"
    REPEATED = "Repeated every [X mins/hours]"
    DAILY_SUMMARY = "Daily summary"

    # Create a new Enum for evaluation frequency.
class EvaluationFrequency(str, Enum):
    """Enumeration for how frequently the alert condition is evaluated."""
    REAL_TIME = "Real-time"
    HOURLY = "Hourly"
    DAILY = "Daily"
    WEEKLY = "Weekly"


class TriggerDetails(BaseModel):
    trigger_type: TriggerType = None
    applies_to: list[str]
    alert_trigger_rules: list[TriggerRule]
    evaluation_frequency: EvaluationFrequency
    grace_period_before_alert: int

class NotificationChannelDetails(BaseModel):
    email: Optional[bool] = None
    slack: Optional[bool] = None
    whatsapp: Optional[bool] = None
    teams: Optional[bool] = None
    sms: Optional[bool] = None
    in_app_notification: Optional[bool] = None


class NotificationRoutingDetails(BaseModel):
    notification_channel: Optional[list[NotificationChannel]] = None
    primary_recipients: Optional[list[User]] = None
    escalation_settings_rules: Optional[list[EscalationRule]] = None
    notification_frequency: Optional[list[NotificationFrequency]]=None
    include_kpi_snapshot: Optional[bool] = None
    include_agent_insights: Optional[bool] = None
    include_action_recommendations: Optional[bool] = None

class MessageTemplateDetails(BaseModel):
    subject: Optional[str] = None
    message: Optional[str] = None
    is_custom_footer : Optional[bool] = False
    message_footer: Optional[str] = None

class ViewSampleNotificationDetails(BaseModel):
    email: Optional[bool] = None
    slack: Optional[bool] = None
    whatsapp: Optional[bool] = None
    teams: Optional[bool] = None
    in_app: Optional[bool] = None
    sms: Optional[bool] = None

class TestAndSaveDetails(BaseModel):
    send_test_alert: bool
    notification_channel: Optional[list[NotificationChannel]] = None

class AlertNotificationInfo(BaseModel):
    name : str
    severity: AlertSeverity
    status : Status

class AlertNotification(BaseMongoModel):
    tenant_id: int
    info: AlertNotificationInfo
    trigger_details: TriggerDetails
    notification_routing: NotificationRoutingDetails
    message_template: MessageTemplateDetails
    test_and_save: TestAndSaveDetails

class AlertNotificationCreate(BaseModel):
    tenant_id: int
    info: AlertNotificationInfo
    trigger_details: TriggerDetails
    notification_routing: NotificationRoutingDetails
    message_template: MessageTemplateDetails
    test_and_save: TestAndSaveDetails


