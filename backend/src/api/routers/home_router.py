import asyncio

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorCollection

from src.core.middleware.auth import get_current_user, get_org_roles
from src.models.base_response import BaseResponse
from src.models.user_auth import RolesData, AuthUser
from src.schemas.collection_deps import get_client_kpis_collection, get_tenant_data_sources_collection, \
    get_alert_notifications_collection, get_data_sources_collection, \
    get_agents_config_collection

router = APIRouter()


@router.get("/", response_model=BaseResponse)
async def home_details(
        current_user: AuthUser = Depends(get_current_user),
        org_data: RolesData = Depends(get_org_roles),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        agents_collection: AsyncIOMotorCollection = Depends(get_agents_config_collection),
        data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        tenant_data_sources_collection: AsyncIOMotorCollection = Depends(get_tenant_data_sources_collection)
):
    client_id = 1 if org_data.tenant_id == 56 else org_data.tenant_id

    # ----------------------------------------------------
    # Run expensive DB queries in parallel
    # ----------------------------------------------------
    (
        client_kpis_doc,
        data_sources_count,
        data_source_connected_count,
        total_agents
    ) = await asyncio.gather(
        client_kpis_collection.find_one({"client_id": client_id}),
        data_sources_collection.count_documents({}),
        tenant_data_sources_collection.count_documents({"tenant_id": client_id}),
        agents_collection.count_documents({"tenant_id": client_id, "status": "active"}),
        return_exceptions=True
    )

    # ----------------------------------------------------
    # KPI Processing — protected
    # ----------------------------------------------------
    kpis_count = live_kpis_count = alerts_configured_count = 0

    try:
        if not isinstance(client_kpis_doc, dict):
            raise ValueError("Invalid KPI doc")

        kpi_packs = client_kpis_doc.get("kpi_packs", [])
        linked_kpis = [
            kpi
            for pack in kpi_packs if isinstance(pack, dict)
            for kpi in pack.get("linked_kpis", [])
            if isinstance(kpi, dict)
        ]

        kpis_count = len(linked_kpis)
        live_kpis_count = sum(1 for kpi in linked_kpis if kpi.get("status") == "complete")
        alerts_configured_count = sum(1 for kpi in linked_kpis if kpi.get("alert_escalation_logic"))

    except Exception:
        # Defaults already 0
        pass

    # ----------------------------------------------------
    # Other metrics fallback if they errored
    # ----------------------------------------------------
    if isinstance(data_sources_count, Exception):
        data_sources_count = 0

    if isinstance(data_source_connected_count, Exception):
        data_source_connected_count = 0

    if isinstance(total_agents, Exception):
        total_agents = 0

    # ----------------------------------------------------
    # Final response payload
    # ----------------------------------------------------
    data = {
        "user_name": current_user.name,
        "total_data_sources": f"{data_source_connected_count} of {data_sources_count} entities connected",
        "total_kpis": f"{live_kpis_count} of {kpis_count} KPIs live",
        "total_agents": total_agents,
        "total_alerts": alerts_configured_count,
        "total_users": org_data.total_users
    }

    return BaseResponse(
        status=True,
        message="Home details fetched successfully.",
        data=data
    )