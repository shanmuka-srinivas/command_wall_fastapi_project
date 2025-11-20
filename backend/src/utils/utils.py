import json
from enum import Enum
from datetime import datetime

from src.models.audit_logs import ValuesChangesDetails, AuditActor, AuditLogs, ChangeDetail
from src.models.base import PyObjectId
from src.models.user_auth import TenantRole, User, Role


class Status(str, Enum):
    """
    Enumeration for the status of a client-specific KPI.
    This can be used to indicate whether the KPI is active, inactive, or archived.
    """
    ACTIVE = "active"
    DRAFT = "draft"
    COMPLETE = "complete"
    INACTIVE = "inactive"
    ARCHIVED = "archived"


from typing import List, Optional, Literal, Mapping, Any, Tuple
from pydantic import BaseModel

# ---------- Trigger Rule ----------
class TriggerRule(BaseModel):
    condition: Optional[str] = None  # e.g. "raise by more than", "drops by less than"
    value: Optional[float] = None  # e.g. 90, 10
    unit: Optional[Literal["%",
    "$",
    "₹",
    "#",
    "minutes",
    "hours",
    "days",
    "units",
    "score",
    "ratio",
    "index"]] = None  # restrict to known units
    time_window_value: Optional[int] = None  # e.g. 10
    time_window_unit: Optional[Literal["Minutes", "Hours", "Days", "Weeks"]] = None

class EscalationRule(BaseModel):
    condition: Optional[str] = None  # e.g. "raise by more than", "drops by less than"
    value: Optional[float] = None  # e.g. 90, 10
    unit: Optional[Literal["%",
    "$",
    "₹",
    "#",
    "minutes",
    "hours",
    "days",
    "units",
    "score",
    "ratio",
    "index"]] = None
    escalate_to: Optional[str] = None  # e.g. "Level 1 Support", "Manager"

# ---------- Escalation Path ----------
class EscalationPath(BaseModel):
    notify: Optional[Role] = None
    time_limit: Optional[str] = None
    max_retries: Optional[int] = None
    escalation_team: Optional[Role] = None


class MessageTemplate(BaseModel):
    subject: Optional[str] = None
    body: Optional[str] = None
    is_custom_footer: Optional[bool] = False
    footer: Optional[str] = None

message_template_strings = [
    "kpi_name",
    "kpi_description",
    "kpi_unit",
    "kpi_frequency",
    "kpi_sector",
    "kpi_category"
]


# ---------- Alert & Escalation Logic ----------
class AlertEscalationLogic(BaseModel):
    trigger_rules: Optional[List[TriggerRule]] = None
    escalation_paths: Optional[List[EscalationPath]] = None
    cooldown_period: Optional[str] = None
    notification_channels: Optional[List[str]] = None  # e.g., ["SMS", "Email", "Slack"]
    auto_assignment_enabled: Optional[bool] = None
    auto_assignment_condition: Optional[str] = None
    auto_assignment_team: Optional[TenantRole] = None
    message_template: Optional[MessageTemplate] = None

class HierarchyNode(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    type: Optional[str] = None
    isExpanded: Optional[bool] = None
    isSelected: Optional[bool] = None
    isChecked: Optional[bool] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    subdomain: Optional[str] = None
    code: Optional[str] = None
    description: Optional[str] = None
    children: Optional[List['HierarchyNode']] = None

# ---------- Ownership & Visibility ----------
class OwnershipVisibility(BaseModel):
    owner: Optional[List[User]] = None
    reviewer: Optional[List[User]] = None
    roles: Optional[List[TenantRole]] = None
    include_on_dashboard: Optional[bool] = True
    include_in_executive_summary: Optional[bool] = True
    apply_to_entities: Optional[HierarchyNode] = None


# ---------- KPI Linkage ----------
class KPILinkage(BaseModel):
    is_parent_kpi: Optional[bool] = None
    linked_sub_kpi_ids: Optional[List[PyObjectId]] = None
    is_sub_kpi: Optional[bool] = None
    linked_parent_kpi_ids: Optional[List[PyObjectId]] = None
    relation_type: Optional[str] = None  # e.g., "aggregation", "dependency"
    relation_note: Optional[str] = None  # e.g., "aggregation", "dependency"


# ---------- Agent Configuration ----------
class AgentConfig(BaseModel):
    enable_event_monitoring: Optional[bool] = None
    hierarchy:Optional[int] = None  # e.g., 1 for team, 2 for department
    agent_id: Optional[List[PyObjectId]] = None
    agent_names: Optional[List[str]] = None
    # allow_agent_override: Optional[bool] = None
    # auto_task_creation: Optional[bool] = None
    # agent_tasks: Optional[List[str]] = None

def compute_display_string(start: Optional[str], end: Optional[str]) -> str:
    """
    Generate display_string based on start and end datetime values.
    """
    if start and end:
        try:
            start_dt = datetime.fromisoformat(start)
            end_dt = datetime.fromisoformat(end)
            return f"{start_dt.strftime('%I %p')} - {end_dt.strftime('%I %p')} (Mon-Fri)"
        except ValueError:
            return "Invalid Time Format"
    elif start and not end:
        return "24/7 Access"
    elif end and not start:
        return "Flexible"
    else:
        return "Anytime"

def get_field_name_from_path(path: str) -> str:
    parts = path.replace(']', '').replace('[', '.').split('.')
    for part in reversed(parts):
        if not part.isdigit():
            return part
    return path  # fallback

def extract_changes(old_data: Mapping[str, Any], new_data: Mapping[str, Any], val1: str) -> Tuple[str, List[ChangeDetail]]:
    """
    Compare two mappings and return:
    - a description of the changes
    - a list of ChangeDetail objects
    """
    changes: List[str] = []
    change_details: List[ChangeDetail] = []
    description = ""

    def compare_values(parent_key: str, old_val: Any, new_val: Any) -> List[str]:
        nested_changes_desc = []
        field_name = get_field_name_from_path(parent_key)
        if isinstance(old_val, dict) and isinstance(new_val, dict):
            all_keys = set(old_val.keys()) | set(new_val.keys())
            for k in all_keys:
                if old_val.get(k) != new_val.get(k):
                    nested_changes_desc.extend(compare_values(f"{parent_key}.{k}", old_val.get(k), new_val.get(k)))
        elif isinstance(old_val, list) and isinstance(new_val, list):
            if len(old_val) == len(new_val):
                for i, (old_item, new_item) in enumerate(zip(old_val, new_val)):
                    if old_item != new_item:
                        nested_changes_desc.extend(compare_values(f"{parent_key}[{i}]", old_item, new_item))
            else:
                # If lists have different lengths, log the whole list change
                nested_changes_desc.append(field_name)
                change_details.append(ChangeDetail(field=field_name, previous_value=old_val, new_value=new_val))
        else:
            # This is a primitive value change
            description_str = f"Updated {field_name} from {old_val} to {new_val}"
            nested_changes_desc.append(description_str)
            change_details.append(ChangeDetail(field=field_name, previous_value=old_val, new_value=new_val))
        return nested_changes_desc

    for field, new_val in new_data.items():
        old_val = old_data.get(field)
        if old_val != new_val:
            nested_changes = compare_values(field, old_val, new_val)
            if len(nested_changes) == 1:
                changes.extend(nested_changes)
            else:
                changes.append(get_field_name_from_path(field))

    if changes:
        if len(changes) == 1:
            change = changes[0]
            if change.startswith("Updated "):
                description = f"{change} in {val1}"
            else:
                description = f"Updated {change} field in {val1}"
        else:
            # field_names = []
            # for change in changes:
            #     if change.startswith("Updated "):
            #         field_names.append(change.split(' ')[1])
            #     else:
            #         field_names.append(change)
            # description = f"Updated fields: {', '.join(field_names)} in {val1}"
            description = f"Updated Multiple fields in {val1}"
    return description, change_details


def create_audit_log_model(
    action_type: str,
    description: str,
    changes: List[ChangeDetail],
    tenant_id: int,
    affected_entity: str,
    actor: Optional[AuditActor] = None,
):
    """
    Create an audit log entry in MongoDB.
    """
    audit_log = AuditLogs(
        tenant_id=tenant_id,
        date_time=datetime.now(),
        actor=actor,
        action_type=action_type,
        description=description,
        affected_entity=affected_entity,
        values_changes=ValuesChangesDetails(changes=changes)
    )
    return audit_log

def get_valid_parsed_values(calculation_logic):
    try:
        parsed_calculation = json.loads(calculation_logic)
        if isinstance(parsed_calculation, str):
            parsed_calculation = json.loads(parsed_calculation)
    except (json.JSONDecodeError, TypeError):
        print("Failed to parse calculation_logic")
        parsed_calculation = None
    service_id_in_calc = parsed_calculation.get("service_id") if isinstance(parsed_calculation,
                                                                            dict) else None
    query_in_calc = parsed_calculation.get("query") if isinstance(parsed_calculation, dict) else None
    return service_id_in_calc, query_in_calc

def add_sub_kpis(
        client_kpis_doc: dict,
        current_kpi_pack_id: PyObjectId,
        current_kpi_id: PyObjectId,
        sub_kpi_ids: List[PyObjectId],
        parent_pack_ids: List[PyObjectId]
):
    """Link sub-KPIs to a parent KPI by updating their kpi_linkage fields."""


    for pack in client_kpis_doc.get("kpi_packs", []):
        if not pack or not isinstance(pack, dict):
            continue
        if PyObjectId(pack.get("kpi_pack_id")) == current_kpi_pack_id:
            for i, kpi in enumerate(pack.get("linked_kpis", [])):
                if not kpi or not isinstance(kpi, dict):
                    continue

                kpi_linkage = kpi.get("kpi_linkage") or {}
                linkage_object = KPILinkage(**kpi_linkage)

                if linkage_object.linked_parent_kpi_ids is None:
                    linkage_object.linked_parent_kpi_ids = []
                if linkage_object.linked_sub_kpi_ids is None:
                    linkage_object.linked_sub_kpi_ids = []

                update_fields = {}

                if str(kpi.get("_id")) in sub_kpi_ids:
                    if current_kpi_id in (linkage_object.linked_sub_kpi_ids or []):
                        pass
                    elif current_kpi_id in (linkage_object.linked_parent_kpi_ids or []):
                        pass
                    else:
                        update_fields["linked_parent_kpi_ids"] = (
                                linkage_object.linked_parent_kpi_ids + [current_kpi_id]
                        )
                        update_fields["is_sub_kpi"] = True


                if str(kpi.get("_id")) in parent_pack_ids:
                    if current_kpi_id in (linkage_object.linked_parent_kpi_ids or []):
                        pass
                    elif current_kpi_id in (linkage_object.linked_sub_kpi_ids or []):
                        pass
                    else:
                        update_fields["linked_sub_kpi_ids"] = (
                                linkage_object.linked_sub_kpi_ids + [current_kpi_id]
                        )
                        update_fields["is_parent_kpi"] = True

                if update_fields:
                    new_linkage = linkage_object.model_copy(update=update_fields)
                    kpi["kpi_linkage"] = new_linkage.model_dump()

                pack["linked_kpis"][i] = kpi

    return client_kpis_doc