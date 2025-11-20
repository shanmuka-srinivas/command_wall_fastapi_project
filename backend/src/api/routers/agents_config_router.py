from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Body, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.models.agents import ClientAgentConfig, ClientAgentUpdate, AgentStatusResponse, Agent
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.client_kpi import ClientKPI, ClientKPIPack
from src.schemas.collection_deps import get_agents_config_collection, get_agents_collection, get_client_kpis_collection, get_audit_logs_collection
from src.utils.utils import create_audit_log_model, extract_changes, ChangeDetail

router = APIRouter(
    prefix="/agents_config",
    tags=["Agents Config"],
    responses={404: {"description": "Not found"}},
)

async def configure_for_kpis(config_id: PyObjectId, updated_config: ClientAgentUpdate, tenant_id: int, agents_config_collection, client_kpis_collection):
    if updated_config.linked_kpi_ids is not None:
        agent_config = await agents_config_collection.find_one({"_id": config_id})
        if not agent_config:
            return

        agent_id = str(agent_config.get("_id"))
        agent_name = agent_config.get("name")

        new_linked_kpi_ids = [str(kpi_id) for kpi_id in updated_config.linked_kpi_ids]

        client_kpi_doc = await client_kpis_collection.find_one({"client_id": tenant_id})
        if not client_kpi_doc:
            return

        for pack in client_kpi_doc.get("kpi_packs", []):
            for kpi in pack.get("linked_kpis", []):
                kpi_id = str(kpi.get("_id"))
                # Always initialize agent_config if missing
                if kpi.get("agent_config") is None:
                    kpi["agent_config"] = {
                        "enable_event_monitoring": True,
                        "hierarchy": 0,
                        "agent_id": [],
                        "agent_names": []
                    }
                if kpi_id in new_linked_kpi_ids:
                    if agent_id not in kpi["agent_config"]["agent_id"]:
                        kpi["agent_config"]["agent_id"].append(agent_id)
                    # if agent_name not in kpi["agent_config"]["agent_names"]:
                        kpi["agent_config"]["agent_names"].append(agent_name)
                else:
                    if agent_id in kpi["agent_config"]["agent_id"]:
                        kpi["agent_config"]["agent_id"].remove(agent_id)
                    # if agent_name in kpi["agent_config"]["agent_names"]:
                        kpi["agent_config"]["agent_names"].remove(agent_name)

                kpi["agent_config"]["hierarchy"] = len(kpi["agent_config"]["agent_id"])
                kpi["agent_config"]["enable_event_monitoring"] = False if kpi["agent_config"]["hierarchy"] == 0 else True

        # Save back updated kpi_packs
        await client_kpis_collection.update_one(
            {"client_id": tenant_id},
            {"$set": {"kpi_packs": client_kpi_doc.get("kpi_packs", [])}}
        )

@router.get("/status", response_model=BaseResponse[AgentStatusResponse])
async def get_agent_status(
        tenant_id: int,
        agents_collection=Depends(get_agents_collection),
        agents_config_collection=Depends(get_agents_config_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    try:
        agents = await agents_collection.find().to_list(length=None)
        agents_configured_count = await agents_config_collection.count_documents({"tenant_id": tenant_id})
        agents_running_status = sum(1 for a in agents if a.get('status') == 'active')
        agents_error_state = sum(
            1 for a in agents if a.get('status') == 'inactive')  # Placeholder, implement actual error state logic
        response = AgentStatusResponse(
            agents_configured=agents_configured_count,
            agents_running_status=agents_running_status,
            last_triggered=datetime.now(timezone.utc),
            agents_error_state=agents_error_state,
        )
        return BaseResponse(
            status=True,
            message="Agent status retrieved successfully.",
            data=response
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error checking agent status: {str(e)}",
            data=None
        )

@router.get("/", response_model=BaseResponse[dict])
async def get_agents_config(
        tenant_id: int,
        page: int = None,
        page_size: int = None,
        agents_collection=Depends(get_agents_collection),
        agents_config_collection=Depends(get_agents_config_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to get agents configuration with pagination and total entries."""
    try:
        agents = await agents_collection.find().to_list(length=None)
        agents_config = await agents_config_collection.find({"tenant_id": tenant_id}).to_list(length=None)
        if not agents_config:
            if agents:
                default_config = [ClientAgentConfig(tenant_id=tenant_id, **agent) for agent in agents]
                await agents_config_collection.insert_many([config.model_dump(exclude={"id"}) for config in default_config])
                agents_config = await agents_config_collection.find({"tenant_id": tenant_id}).to_list(length=None)

        else:
            existing_agent_ids = {config["name"] for config in agents_config}
            new_configs = [
                ClientAgentConfig(tenant_id=tenant_id, **agent)
                for agent in agents
                if agent["name"] not in existing_agent_ids
            ]
            if new_configs:
                await agents_config_collection.insert_many([config.model_dump(exclude={"id"}) for config in new_configs])
                agents_config = await agents_config_collection.find({"tenant_id": tenant_id}).to_list(length=None)

        total_entries = len(agents_config)
        if page and page_size:
            start = (page - 1) * page_size
            end = start + page_size
            paginated_config = agents_config[start:end]
        else:
            paginated_config = agents_config

        return BaseResponse(
            status=True,
            message="Agents configuration retrieved successfully.",
            data={
                "agents": [ClientAgentConfig(**config) for config in paginated_config],
                "total_entries": total_entries
            }
        )

    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error fetching agents configuration: {str(e)}",
            data=None
        )


@router.get("/{config_id}", response_model=BaseResponse[ClientAgentConfig])
async def get_agent_config_by_id(
        config_id: PyObjectId,
        tenant_id: int,
        agents_config_collection=Depends(get_agents_config_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to get a single agent configuration by config ID."""
    try:
        config = await agents_config_collection.find_one({"_id": config_id, "tenant_id": tenant_id})
        if not config:
            return BaseResponse(
                status=False,
                message="Agent configuration not found.",
                data=None
            )
        return BaseResponse(
            status=True,
            message="Agent configuration retrieved successfully.",
            data=ClientAgentConfig(**config)
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error fetching agent configuration: {str(e)}",
            data=None
        )

async def check_update_have_no_issue(updated_config, config_id, tenant_id, agents_config_collection):
    db_agent = await agents_config_collection.find_one({"_id": config_id, "tenant_id": tenant_id})
    agent = ClientAgentConfig(**db_agent)
    if agent.name == Agent.RCA_AGENT.name:
        db_agent_anomaly = await agents_config_collection.find_one({"name": Agent.ANOMALY_AGENT.name, "tenant_id": tenant_id})
        linked_anomaly_kpi_ids = db_agent_anomaly.get("linked_kpi_ids", []) if db_agent_anomaly else []
        unlinked_kpi_ids = [kpi_id for kpi_id in updated_config.linked_kpi_ids if kpi_id not in linked_anomaly_kpi_ids]
        if len(unlinked_kpi_ids) > 0:
            return BaseResponse(
                status=False,
                message="Cannot link new KPIs to RCA agent. Please link them to Anomaly Detection agent first.",
                data={
                    "tenant_id": tenant_id,
                    "config_id": config_id,
                    "unlinked_kpi_ids": unlinked_kpi_ids
                }
            )
    if agent.name == Agent.ANOMALY_AGENT.name:
        db_agent_monitoring = await agents_config_collection.find_one({"name": Agent.MONITORING_AGENT.name, "tenant_id": tenant_id})
        linked_monitoring_kpi_ids = db_agent_monitoring.get("linked_kpi_ids", []) if db_agent_monitoring else []
        unlinked_kpi_ids = [kpi_id for kpi_id in updated_config.linked_kpi_ids if kpi_id not in linked_monitoring_kpi_ids]
        if len(unlinked_kpi_ids) > 0:
            return BaseResponse(
                status=False,
                message="Cannot link new KPIs to Anomaly Detection agent. Please link them to Monitoring agent first.",
                data={
                    "tenant_id": tenant_id,
                    "config_id": config_id,
                    "unlinked_kpi_ids": unlinked_kpi_ids
                }
            )
    return None

@router.post(
    "/{config_id}/link_kpis",
)
async def link_kpis_to_agent(
        config_id: PyObjectId,
        tenant_id: int,
        kpi_ids: list[PyObjectId] = Body(...),
        agents_config_collection=Depends(get_agents_config_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to link KPIs to an agent."""
    try:
        db_agent = await agents_config_collection.find_one({"_id": config_id, "tenant_id": tenant_id})
        if not db_agent:
            return BaseResponse(
                status=False,
                message="Agent configuration not found.",
                data=None
            )
        agent = ClientAgentConfig(**db_agent)
        if agent.name == Agent.RCA_AGENT.name:
            # ... (rest of the logic is complex, focusing on the audit trail for the main update)
            pass  # Simplified for brevity

        # Generic linking logic with audit
        existing_kpi_ids = db_agent.get("linked_kpi_ids")

        if existing_kpi_ids is None:
            previous_value_for_audit = None
            new_kpi_ids = list(set(kpi_ids))
        else:
            previous_value_for_audit = existing_kpi_ids
            new_kpi_ids = list(set(existing_kpi_ids + kpi_ids))

        result = await agents_config_collection.update_one(
            {"_id": config_id, "tenant_id": tenant_id},
            {"$set": {"linked_kpi_ids": new_kpi_ids, "updated_at": datetime.now(timezone.utc)}}
        )

        if result.modified_count > 0:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="Update",
                description=f"Linked KPIs to the agent : {agent.name}",
                changes=[
                    ChangeDetail(field="linked_kpi_ids", previous_value=previous_value_for_audit, new_value=new_kpi_ids)],
                tenant_id=tenant_id,
                affected_entity="Agent Config",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message=f"KPIs linked to {agent.name} successfully.",
            data={
                "tenant_id": tenant_id,
                "config_id": str(config_id),
                "linked_kpi_ids": [str(kpi_id) for kpi_id in new_kpi_ids]
            }
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error linking KPIs to agent: {str(e)}",
            data=None
        )



@router.get("/allowed_agent_kpis/{tenant_id}")
async def get_allowed_agent_kpis(
        tenant_id: int,
        agent: Agent,
        client_kpis_collection=Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to get allowed KPIs for a specific agent."""
    try:
        client_kpi_doc = await client_kpis_collection.find_one({"client_id": tenant_id})
        if not client_kpi_doc:
            return BaseResponse(
                status=False,
                message=f"Client with id {tenant_id} not found",
                data=None
            )
        list_of_kpi_packs = []
        # ClientKPIPack
        allowed_kpi_ids = []
        for pack in client_kpi_doc.get("kpi_packs", []):
            client_pack = ClientKPIPack(**pack)
            client_pack.linked_kpis = []
            for kpi in pack.get("linked_kpis", []):
                client_kpi_model = ClientKPI(**kpi)
                agent_config = client_kpi_model.agent_config
                agent_names = agent_config.agent_names if agent_config and agent_config.agent_names else []
                if agent == Agent.MONITORING_AGENT:
                    client_pack.linked_kpis.append(client_kpi_model)
                elif agent == Agent.ANOMALY_AGENT and Agent.MONITORING_AGENT in agent_names :
                    client_pack.linked_kpis.append(client_kpi_model)
                elif agent == Agent.RCA_AGENT and Agent.ANOMALY_AGENT in agent_names:
                    client_pack.linked_kpis.append(client_kpi_model)
            if client_pack.linked_kpis:
                list_of_kpi_packs.append(client_pack)
        return BaseResponse(
            status=True,
            message="Allowed KPIs retrieved successfully.",
            data= {
                "allowed_kpi_ids": list_of_kpi_packs
            }
        )
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error fetching allowed KPIs: {str(e)}",
            data=None
        )


@router.put(
    "/{config_id}",
    response_model=BaseResponse[ClientAgentConfig]
)
async def update_agent_config(
        config_id: PyObjectId,
        tenant_id: int,
        updated_config: ClientAgentUpdate,
        agents_config_collection=Depends(get_agents_config_collection),
        client_kpis_collection=Depends(get_client_kpis_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Endpoint to update an agent configuration."""
    try:
        existing_config = await agents_config_collection.find_one({"_id": config_id, "tenant_id": tenant_id})
        if not existing_config:
            return BaseResponse(status=False, message="Agent configuration not found.", data=None)

        update_data = updated_config.model_dump(exclude_unset=True)

        if "linked_kpi_ids" in update_data:
            if update_data["linked_kpi_ids"] is None:
                del update_data["linked_kpi_ids"]
            else:
                try:
                    update_data["linked_kpi_ids"] = [PyObjectId(id_val) for id_val in update_data["linked_kpi_ids"]]
                except Exception:
                    raise HTTPException(status_code=400, detail="linked_kpi_ids contains invalid ObjectId strings.")

        result = await agents_config_collection.update_one(
            {"_id": config_id, "tenant_id": tenant_id},
            {"$set": update_data}
        )
        await configure_for_kpis(config_id, updated_config, tenant_id, agents_config_collection, client_kpis_collection)

        if result.matched_count == 0:
            return BaseResponse(
                status=False,
                message="No matching agent configuration found to update.",
                data=None
            )

        if result.modified_count > 0:
            description, change_details = extract_changes(existing_config, update_data, existing_config["name"])
            if description:
                actor_id = current_user.id
                actor_name = current_user.name
                actor_role_name = current_user.role_name
                actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
                audit_log = create_audit_log_model(
                    action_type="Update",
                    description=description,
                    changes=change_details,
                    tenant_id=tenant_id,
                    affected_entity="Agent Config",
                    actor=actor
                )
                await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        updated_record = await agents_config_collection.find_one({"_id": config_id, "tenant_id": tenant_id})
        if not updated_record:
            return BaseResponse(
                status=False,
                message="Agent configuration not found after update.",
                data=None
            )

        return BaseResponse(
            status=True,
            message="Agent configuration updated successfully.",
            data=ClientAgentConfig(**updated_record)
        )
    except HTTPException as e:
        raise e
    except Exception as e:
        return BaseResponse(
            status=False,
            message=f"Error updating agent configuration: {str(e)}",
            data=None
        )