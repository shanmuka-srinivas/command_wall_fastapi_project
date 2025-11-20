import random

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection

from src.core.middleware.auth import get_current_user, get_org_roles
from src.models.agents import ClientAgentConfig
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.user_auth import AuthUser, RolesData
from src.schemas.collection_deps import get_kpi_template_collection, get_kpi_card_collection, \
    get_client_kpis_collection, get_kpi_widget_collection, get_kpi_achieved_value_collection, \
    get_agents_config_collection

router = APIRouter()


@router.get("/{role_id}", status_code=200)
async def get_client_kpis(
        role_id: int,
        kpi_templates_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
        kpi_cards_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
        kpi_widget_collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        current_user: AuthUser = Depends(get_current_user),
        org_data: RolesData = Depends(get_org_roles)
):
    """
    Fetch KPI cards for a template and populate their KPIs from client_kpis_collection.
    """
    try:
        client_id = 1 if org_data.tenant_id == 56 else org_data.tenant_id
        # Fetch all client KPI data (for this client)
        client_kpis_docs = await client_kpis_collection.find({"client_id": client_id}).to_list(length=1000)
        if not client_kpis_docs:
            return BaseResponse(
                status=True,
                message=f"No KPIs found for client_id: {client_id}",
                data={"cards": []}
            )
        template = await kpi_templates_collection.find_one({"roles.id": role_id})
        if not template:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message=f"KPI Template with the role_id: {role_id} not found",
                data={"cards": []}
            )
        all_client_kpis = []

        # Flatten out all kpis from nested kpi_packs
        for doc in client_kpis_docs:
            for pack in doc.get("kpi_packs", []):
                for kpi in pack.get("linked_kpis", []):
                    all_client_kpis.append(kpi)

        result_cards = {}
        card_response_list = []

        # Iterate through template cards
        for card_id in template.get("linked_cards", []):
            card = await kpi_cards_collection.find_one({"_id": card_id})
            if not card:
                continue

            card_response = {
                "card_id": str(card.get("_id")),
                "drilldown_enabled": card.get("drilldown_enabled", True),
                "title": card.get("card_name", ""),
                "template_id": str(template.get("_id")),
                "template_type": template.get("layout_type", ""),
                # "kpi_type": card.get("kpi_type", ""),
                # "render_order": card.get("render_order", 0),
                "kpis": []
            }

            # For each widget in the card
            for widget_id in card.get("linked_widgets", []):
                widget = await kpi_widget_collection.find_one({"_id": widget_id})
                if not widget:
                    continue
                data_source = widget.get("data_source") or {}
                source_kpi_id = data_source.get("source_kpi_id")
                if not source_kpi_id:
                    continue

                # Match widget’s source_kpi_id to a KPI from client_kpis_collection
                matched_kpi = next(
                    (k for k in all_client_kpis if str(k.get("_id")) == str(source_kpi_id)), None
                )

                if matched_kpi:
                    agent_config = matched_kpi.get("agent_config") or {}
                    monitored_by = agent_config.get("agent_names", [])
                    if not isinstance(monitored_by, list):
                        monitored_by = [monitored_by] if monitored_by else []
                    kpi_threshold_config = matched_kpi.get("kpi_threshold_config") or {}

                    latest_doc = await kpi_achieved_value_collection.find_one(
                        {
                            "client": client_id,
                            "kpi_threshold": str(matched_kpi.get("_id"))
                        },
                        sort=[("logged_at", -1)]  # -1 means descending order
                    )
                    achieved_value = latest_doc.get("logged_value") if latest_doc else None

                    card_response["kpis"].append({
                        "kpi_id": str(matched_kpi.get("_id")),
                        "name": matched_kpi.get("name"),
                        "monitored_by": monitored_by,
                        "formula": matched_kpi.get("calculation_logic"),
                        "target": kpi_threshold_config.get("target_value"),
                        "threshold_value": kpi_threshold_config,
                        "achieved": f"{float(achieved_value):.2f}" if achieved_value is not None else None,
                        # "trend": matched_kpi.get("trend"),
                        "data_unit": matched_kpi.get("unit"),
                        # "threshold_alert": matched_kpi.get("threshold_alert"),
                        "calculated": achieved_value is not None,
                        # "data": matched_kpi.get("data", {}),
                        "frequency": matched_kpi.get("frequency"),
                        "source": matched_kpi.get("datasource"),
                    })

            card_response_list.append(card_response)
        result_cards["cards"] = card_response_list

        return BaseResponse(
            status=True,
            message="Successfully Retrieved Client KPIs",
            data=result_cards,
        )

    except HTTPException:
        raise  # re-raise known HTTP errors unchanged

    except Exception as e:
        # Catch-all for unexpected errors
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.get("/drilldown/{kpi_id}")
async def get_drilldown_kpi(
        kpi_id: PyObjectId,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        current_user: AuthUser = Depends(get_current_user),
        org_data: RolesData = Depends(get_org_roles)
):
    """
    Fetch drilldown data for a specific KPI.
    """
    try:
        client_id = 1 if org_data.tenant_id == 56 else org_data.tenant_id
        kpi_data = {}
        client_kpis_docs = await client_kpis_collection.find({"client_id": client_id}).to_list(length=1000)
        all_client_kpis = []

        # Flatten out all kpis from nested kpi_packs
        for doc in client_kpis_docs:
            for pack in doc.get("kpi_packs", []):
                for kpi in pack.get("linked_kpis", []):
                    all_client_kpis.append(kpi)

        matched_kpi = next(
            (k for k in all_client_kpis if str(k.get("_id")) == str(kpi_id)), None
        )
        if not matched_kpi:
            return BaseResponse(
                status=False,
                message=f"KPI with the id: {kpi_id} not found for client: {client_id}",
                data={},
            )

        # --- Safely extract threshold and linkage configs ---
        kpi_threshold_config = matched_kpi.get("kpi_threshold_config") or {}
        kpi_linkage = matched_kpi.get("kpi_linkage") or {}

        latest_doc = await kpi_achieved_value_collection.find_one(
            {
                "client": client_id,
                "kpi_threshold": str(matched_kpi.get("_id"))
            },
            sort=[("logged_at", -1)]  # -1 means descending order
        )

        achieved_value = latest_doc.get("logged_value") if latest_doc else None

        agent_config = matched_kpi.get("agent_config") or {}
        monitored_by = agent_config.get("agent_names", [])
        if not isinstance(monitored_by, list):
            monitored_by = [monitored_by] if monitored_by else []

        # --- Extract safe values from configs ---
        target_val = kpi_threshold_config.get("target_value")
        relation_type = kpi_linkage.get("relation_type", "")

        # Dummy year data
        years_data = [
            {"year": 2020, "target": target_val, "achieved": None},
            {"year": 2021, "target": target_val, "achieved": None},
            {"year": 2022, "target": target_val, "achieved": None},
            {"year": 2023, "target": target_val, "achieved": None},
            {"year": 2024, "target": target_val, "achieved": None}
        ]

        for item in years_data:
            if achieved_value is not None:
                digits_before_point = len(str(int(abs(achieved_value)))) if abs(achieved_value) >= 1 else 1
                range_padding = 10 ** (digits_before_point - 1)
                # Ensure minimum padding of 10 for any value less than 10
                if abs(achieved_value) < 10:
                    range_padding = 10
                low = max(0, achieved_value - range_padding)  # prevent negative values
                high = achieved_value + range_padding
                item["achieved"] = round(random.uniform(low, high), 2)
            else:
                item["achieved"] = round(random.uniform(0.0, 100.0), 2)

        # --- Main KPI Data ---
        kpi_data["kpi"] = {
            "kpi_id": str(matched_kpi.get("_id")),
            "name": matched_kpi.get("name"),
            "monitored_by": monitored_by,
            "formula": matched_kpi.get("calculation_logic"),
            "target": target_val,
            "threshold_value": kpi_threshold_config,
            "achieved": f"{float(achieved_value):.2f}" if achieved_value is not None else None,
            "data_unit": matched_kpi.get("unit"),
            "calculated": achieved_value is not None,
        }

        # --- Chart Data ---
        kpi_data["kpi"]["data"] = {
            "title": f"{matched_kpi.get('name')} Over Time Performance Data",
            "chart_type": "bar",
            "data_years": years_data
        }

        # --- Linked Sub-KPIs ---
        kpi_data["affected_by_sub_kpi"] = []
        linked_sub_kpi_ids = kpi_linkage.get("linked_sub_kpi_ids", [])
        if not isinstance(linked_sub_kpi_ids, list):
            linked_sub_kpi_ids = [linked_sub_kpi_ids] if linked_sub_kpi_ids else []

        for sub_kpi_id in linked_sub_kpi_ids:
            sub_kpi = next(
                (k for k in all_client_kpis if str(k.get("_id")) == str(sub_kpi_id)),
                None,
            )
            if sub_kpi:
                sub_kpi_obj = {
                    "sub_kpi_id": str(sub_kpi.get("_id")),
                    "sub_kpi_name": sub_kpi.get("name", ""),
                    "relationship": relation_type,
                    "description": sub_kpi.get("description", ""),
                    "unit": sub_kpi.get("unit", ""),
                    "frequency": sub_kpi.get("frequency", ""),
                    "category": sub_kpi.get("category", ""),
                    "sector": sub_kpi.get("sector", ""),
                    "tags": sub_kpi.get("tags", []),
                }
                kpi_data["affected_by_sub_kpi"].append(sub_kpi_obj)

        # --- Extra placeholders ---
        kpi_data["agents_actions_for_critical"] = []
        kpi_data["recommended_insights"] = []

        return BaseResponse(
            status=True,
            message="Successfully Retrieved Drilldown KPI Data",
            data=kpi_data,
        )

    except Exception as e:
        # Catch-all for unexpected errors
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.get("/role/{role_id}", status_code=200)
async def get_client_template_kpis(
        role_id: int,
        kpi_templates_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
        kpi_cards_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
        kpi_widget_collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        agents_config_collection: AsyncIOMotorCollection = Depends(get_agents_config_collection),
        current_user: AuthUser = Depends(get_current_user),
        org_data: RolesData = Depends(get_org_roles)
):
    """
    Fetch KPI cards for a template based on role ID and populate their KPIs from client_kpis_collection.
    """
    try:
        client_id = 1 if org_data.tenant_id == 56 else org_data.tenant_id
        # Fetch all client KPI data (for this client)
        client_kpis_docs = await client_kpis_collection.find({"client_id": client_id}).to_list(length=1000)
        if not client_kpis_docs:
            return BaseResponse(
                status=True,
                message=f"No KPIs found for client_id: {client_id}",
                data={"cards": []}
            )
        agents_config = await agents_config_collection.find({"tenant_id": client_id}).to_list(length=None)
        # Find template by role ID
        template = await kpi_templates_collection.find_one({"roles.id": role_id})
        if not template:
            return BaseResponse(
                status=True,
                message=f"KPI Template with the role_id: {role_id} not found",
                data=[]
            )
        all_client_kpis = []

        # Flatten out all kpis from nested kpi_packs
        for doc in client_kpis_docs:
            for pack in doc.get("kpi_packs", []):
                for kpi in pack.get("linked_kpis", []):
                    all_client_kpis.append(kpi)

        # Get all widget IDs from all cards in the template
        all_widget_ids = []
        for card_id in template.get("linked_cards", []):
            card = await kpi_cards_collection.find_one({"_id": card_id})
            if card and "linked_widgets" in card:
                all_widget_ids.extend(card["linked_widgets"])

        # Find KPIs that match the widgets in the template
        template_kpis = []
        matched_kpi_ids = []
        # Iterate through template cards
        for card_id in template.get("linked_cards", []):
            card = await kpi_cards_collection.find_one({"_id": card_id})
            if not card:
                continue
            # For each widget in the card
            for widget_id in card.get("linked_widgets", []):
                widget = await kpi_widget_collection.find_one({"_id": widget_id})
                if not widget:
                    continue

                source_kpi_id = widget.get("data_source", {}).get("source_kpi_id")
                if not source_kpi_id:
                    continue

                # Match widget’s source_kpi_id to a KPI from client_kpis_collection
                matched_kpi = next(
                    (k for k in all_client_kpis if str(k.get("_id")) == str(source_kpi_id)), None
                )

                if matched_kpi:
                    agent_config = matched_kpi.get("agent_config") or {}
                    monitored_by = agent_config.get("agent_names", [])
                    if not isinstance(monitored_by, list):
                        monitored_by = [monitored_by] if monitored_by else []

                    latest_doc = await kpi_achieved_value_collection.find_one(
                        {
                            "client": client_id,
                            "kpi_threshold": str(matched_kpi.get("_id"))
                        },
                        sort=[("logged_at", -1)]  # -1 means descending order
                    )
                    achieved_value = latest_doc.get("logged_value") if latest_doc else None
                    matched_kpi_ids.append(PyObjectId(matched_kpi.get("_id")))
                    # Add the matched KPI to our list instead of card format
                    # Create a ClientKPI-like object with additional data
                    kpi_obj = {
                        **matched_kpi,  # Include all original KPI data
                        "achieved": f"{float(achieved_value):.2f}" if achieved_value is not None else None,
                    }
                    template_kpis.append(kpi_obj)
        agents_config_list = [ClientAgentConfig(**config) for config in agents_config]

        updated_agents = []
        for agent in agents_config_list:
            agent.linked_kpi_ids = [kpi_id for kpi_id in agent.linked_kpi_ids if kpi_id in matched_kpi_ids]
            updated_agents.append(agent)

        return BaseResponse(
            status=True,
            message="Successfully Retrieved Client KPIs for Role Template",
            data={
                "template_id": str(template.get("_id")),
                "kpis": template_kpis,
                "agents": [agent.dict() for agent in updated_agents],
            },
        )
    except Exception as e:
        # Catch-all for unexpected errors
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")
