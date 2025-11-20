from fastapi import APIRouter

from src.api.routers import (
    kpi_packs_router,
    client_kpi_router,
    agents_router,
    super_kpi_routes,
    access_control_routes,
    kpi_visualization_router,
    laravel_router,
    agents_config_router,
    alert_notification_router,
    audit_logs_routes,
    action_items_router, kpi_compute_router,
    user_kpi_apis,
    datasource_router,
    bitrix24_router,
    datasource_configure_router, kpi_achieved_router,
    home_router
)
from src.api.routers import (
    tenant_mongo,
    datasource_mongo,
    tenant_datasources_mongo,
    tenant_datasource_services_mongo
)

base_router = APIRouter()

base_router.include_router(super_kpi_routes.router, prefix="/super_kpis", tags=["SuperKPIs"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(kpi_packs_router.router, prefix="/kpi_packs",tags=["KPI Packs"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(client_kpi_router.router, prefix="/client_kpis",tags=["Client KPIs"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(access_control_routes.router, prefix="/access_control", tags=["Access Control"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(agents_router.router, prefix="/agents", tags=["Agents"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(kpi_visualization_router.router, prefix="/visualizations", tags=["KPI Visualizations"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(alert_notification_router.router, prefix="/alert_notifications", tags=["Alert Notifications"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(audit_logs_routes.router, prefix="/audit_logs", tags=["Audit Logs"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(action_items_router.router, prefix="/action_items", tags=["Action Items"],
    responses={404: {"description": "Not found"}},)
base_router.include_router(
    laravel_router.router,
)
base_router.include_router(
    agents_config_router.router,
)

base_router.include_router(bitrix24_router.router, prefix="", tags=["Bitrix24 Integration"],
    responses={404: {"description": "Not found"}},)

base_router.include_router(
    datasource_router.router, prefix="/datasource", tags=["Datasource's"],
    responses={404: {"description": "Not found"}},
)
base_router.include_router(home_router.router, prefix="/home", tags=["Home"], 
    responses={404: {"description": "Not found"}},)
base_router.include_router(
    user_kpi_apis.router, prefix="/user_kpi_apis", tags=["User KPI APIs"],
    responses={404: {"description": "Not found"}},
)
base_router.include_router(
    kpi_achieved_router.router, prefix="/kpi_achieved_value", tags=["KPI Achieved Value"],
    responses={404: {"description": "Not found"}},
)
base_router.include_router(datasource_configure_router.router)

# MongoDB-based tenant and data source management
base_router.include_router(tenant_mongo.router)
base_router.include_router(datasource_mongo.router)
base_router.include_router(tenant_datasources_mongo.router)
base_router.include_router(tenant_datasource_services_mongo.router)
base_router.include_router(kpi_compute_router.router)