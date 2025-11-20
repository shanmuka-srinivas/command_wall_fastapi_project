from typing import Callable
from motor.motor_asyncio import AsyncIOMotorCollection
from src.core.database import mongodb


def get_db_collection(name: str) -> Callable[[], AsyncIOMotorCollection]:
    """Returns a dependency that provides a collection."""
    def dependency() -> AsyncIOMotorCollection:
        return mongodb.db[name]
    return dependency


get_kpi_collection = get_db_collection("super_kpis")
get_kpi_pack_collection = get_db_collection("kpi_packs")
get_client_kpis_collection = get_db_collection("client_kpis")
get_agents_collection = get_db_collection("kpi_agents")
get_agents_config_collection = get_db_collection("agents_config")
get_kpi_template_collection = get_db_collection("kpi_templates")
get_kpi_card_collection = get_db_collection("kpi_cards")
get_kpi_widget_collection = get_db_collection("kpi_widgets")
get_access_control_collection = get_db_collection("access_control")
get_alert_notifications_collection = get_db_collection("alert_notifications")
get_audit_logs_collection = get_db_collection("audit_logs")
get_tenants_collection = get_db_collection("tenants")
get_data_sources_collection = get_db_collection("data_sources")
get_tenant_data_sources_collection = get_db_collection("tenant_data_sources")
get_tenant_data_source_services_collection = get_db_collection("tenant_data_source_services")
get_kpi_achieved_value_collection = get_db_collection("kpi_achieved_value")
# Action Items collections
get_action_items_collection = get_db_collection("action_items")
get_action_item_history_collection = get_db_collection("action_item_history")