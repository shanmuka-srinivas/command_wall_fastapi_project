from datetime import datetime, timezone
from typing import List, Optional, Union
import copy
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from src.api.routers.kpi_achieved_router import create_kpi_achieved_value_func
from src.api.routers.kpi_compute_router import ASTProcessor
from src.database.duckdb_raw_data import duckdb_raw_data_manager
from src.models.agents import ClientAgentConfig, KPIAgent
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.client_kpi import ClientImportCreate, ClientKPI, ClientKPIPack, ClientLinkedKPIs, ClientKPIUpdate, \
    ClientKPICreate
from src.schemas.collection_deps import (get_kpi_collection, get_kpi_pack_collection, get_client_kpis_collection,
                                         get_audit_logs_collection, get_agents_collection, get_agents_config_collection,
                                         get_tenant_data_source_services_collection, get_kpi_achieved_value_collection)
from src.utils.utils import create_audit_log_model, extract_changes, ChangeDetail, get_valid_parsed_values, Status, \
    add_sub_kpis
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor

router = APIRouter()


@router.post(path="/import_client_kpis", status_code=status.HTTP_201_CREATED)
async def import_client_kpis(
        req_body: ClientImportCreate,
        kpi_collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        kpi_pack_collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """
    Import client KPIs from a list of dictionaries.
    Validates KPI IDs exist and creates or updates client KPIs.
    """
    actor_id = current_user.id
    actor_name = current_user.name
    actor_role_name = current_user.role_name
    actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
    if req_body.client_id <= 0:
        raise HTTPException(status_code=400, detail="Invalid client_id")

    kpi_pack = await kpi_pack_collection.find_one({"_id": req_body.kpi_pack_id})
    if not kpi_pack:
        raise HTTPException(status_code=404, detail=f"KPI Pack with id {req_body.kpi_pack_id} not found")

    imported_kpis = []
    if req_body.imported_kpi_ids:
        for kpi_id in req_body.imported_kpi_ids:
            kpi_data = await kpi_collection.find_one({"_id": kpi_id})
            if not kpi_data:
                raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")

            client_kpi = ClientKPI(
                **kpi_data,
                super_kpi_id=kpi_id,
                datasource=req_body.datasource
            )
            imported_kpis.append(client_kpi)

    existing_client_doc = await client_kpis_collection.find_one({"client_id": req_body.client_id})
    kpi_names = ", ".join([kpi.name for kpi in imported_kpis])

    if existing_client_doc:
        client_linked_kpis = ClientLinkedKPIs(**existing_client_doc)

        pack_to_update = None
        for pack in client_linked_kpis.kpi_packs:
            if pack.kpi_pack_id == req_body.kpi_pack_id:
                pack_to_update = pack
                break

        if pack_to_update:
            existing_kpi_ids = {kpi.super_kpi_id for kpi in pack_to_update.linked_kpis}
            new_kpis_to_add = [kpi for kpi in imported_kpis if kpi.super_kpi_id not in existing_kpi_ids]
            if new_kpis_to_add:
                pack_to_update.linked_kpis.extend(new_kpis_to_add)
            else:
                return {"status": True, "message": "No new KPIs to add."}
        else:
            client_linked_kpis.kpi_packs.append(
                ClientKPIPack(
                    kpi_pack_id=req_body.kpi_pack_id,
                    name=kpi_pack.get("name"),
                    description=kpi_pack.get("description"),
                    image_url=kpi_pack.get("image_url"),
                    sector=kpi_pack.get("sector"),
                    linked_kpis=imported_kpis
                )
            )

        client_linked_kpis.updated_at = datetime.now(timezone.utc)

        update_data = client_linked_kpis.model_dump(by_alias=True, exclude={"id"})

        result = await client_kpis_collection.update_one(
            {"client_id": req_body.client_id},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(status_code=500, detail="Failed to update existing client KPIs")

        audit_log = create_audit_log_model(
            action_type="Update",
            description=f"Imported KPIs to the pack {kpi_pack.get('name')} for the client {req_body.client_id}",
            changes=[ChangeDetail(field="imported_kpis", new_value="New KPI's")],
            tenant_id=req_body.client_id,
            affected_entity="Client KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return {"status": True, "message": f"Client KPIs updated successfully for client {req_body.client_id}."}
    else:
        new_kpi_pack = ClientKPIPack(
            kpi_pack_id=req_body.kpi_pack_id,
            name=kpi_pack.get("name"),
            description=kpi_pack.get("description"),
            image_url=kpi_pack.get("image_url"),
            sector=kpi_pack.get("sector"),
            linked_kpis=imported_kpis
        )
        client_linked_kpis = ClientLinkedKPIs(
            client_id=req_body.client_id,
            kpi_packs=[new_kpi_pack]
        )
        insert_data = client_linked_kpis.model_dump(by_alias=True, exclude={"id"})
        result = await client_kpis_collection.insert_one(insert_data)
        if not result.acknowledged:
            raise HTTPException(status_code=500, detail="Failed to create new client KPIs")

        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Imported KPIs ({kpi_names}) to new pack {kpi_pack.get('name')} for client {req_body.client_id}",
            changes=[ChangeDetail(field="imported_kpis", new_value=kpi_names)],
            tenant_id=req_body.client_id,
            affected_entity="Client KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return {"status": True, "message": f"Client KPIs created successfully for client {req_body.client_id}."}


@router.post("/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis", status_code=status.HTTP_201_CREATED)
async def create_client_kpi(
        client_id: int,
        kpi_pack_id: PyObjectId,
        kpi_data: ClientKPICreate,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_pack_collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Create a new KPI for a client."""
    actor_id = current_user.id
    actor_name = current_user.name
    actor_role_name = current_user.role_name
    actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
    kpi_pack = await kpi_pack_collection.find_one({"_id": kpi_pack_id})
    if not kpi_pack:
        raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")

    client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
    new_kpi = ClientKPI(**kpi_data.model_dump(), _id=PyObjectId())

    # Handle KPI linkage if present in the kpi_data
    kpi_linkage = kpi_data.kpi_linkage.model_dump() if kpi_data.kpi_linkage else {}
    linked_sub_kpi_ids = kpi_linkage.get("linked_sub_kpi_ids", [])
    linked_parent_kpi_ids = kpi_linkage.get("linked_parent_kpi_ids", [])

    if isinstance(linked_sub_kpi_ids, list) and len(linked_sub_kpi_ids) > 0:
        kpi_linkage["is_parent_kpi"] = True
    if isinstance(linked_parent_kpi_ids, list) and len(linked_parent_kpi_ids) > 0:
        kpi_linkage["is_sub_kpi"] = True

    # Check for intersection to prevent circular references
    if isinstance(linked_sub_kpi_ids, list) and isinstance(linked_parent_kpi_ids, list):
        intersection = set(linked_sub_kpi_ids) & set(linked_parent_kpi_ids)
        if intersection:
            return BaseResponse(
                status=False,
                message="Both linked_sub_kpi_ids and linked_parent_kpi_ids cannot have common KPI IDs.",
                data=None
            )

    # Update the new_kpi with linkage information
    if kpi_linkage:
        existing_linkage = new_kpi.kpi_linkage.model_dump() if new_kpi.kpi_linkage else {}
        merged_linkage = {**existing_linkage, **kpi_linkage}
        new_kpi.kpi_linkage = merged_linkage

    if client_kpis_doc:
        client_linked_kpis = ClientLinkedKPIs(**client_kpis_doc)
        pack_to_update = None
        for pack in client_linked_kpis.kpi_packs:
            if pack.kpi_pack_id == kpi_pack_id:
                pack_to_update = pack
                break
        
        if pack_to_update:
            pack_to_update.linked_kpis.append(new_kpi)
        else:
            new_pack = ClientKPIPack(
                kpi_pack_id=kpi_pack_id,
                name=kpi_pack.get("name"),
                description=kpi_pack.get("description"),
                sector=kpi_pack.get("sector"),
                linked_kpis=[new_kpi]
            )
            client_linked_kpis.kpi_packs.append(new_pack)

        client_linked_kpis.updated_at = datetime.now(timezone.utc)
        update_data = client_linked_kpis.model_dump(by_alias=True, exclude={"id"})

        # Apply sub KPI linkage if needed before saving
        if isinstance(linked_sub_kpi_ids, list) and len(linked_sub_kpi_ids) > 0:
            update_data = add_sub_kpis(update_data, kpi_pack_id, new_kpi.id, linked_sub_kpi_ids, linked_parent_kpi_ids)

        result = await client_kpis_collection.update_one(
            {"client_id": client_id},
            {"$set": update_data}
        )
        if result.modified_count > 0:
            audit_log = create_audit_log_model(
                action_type="Create",
                description=f"Created new KPI '{kpi_data.name}' for client {client_id}",
                changes=[ChangeDetail(field="kpi", new_value=kpi_data.name)],
                tenant_id=client_id,
                affected_entity="Client KPI",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        if result.modified_count == 0:
            raise HTTPException(status_code=500, detail="Failed to create KPI")
    else:
        new_pack = ClientKPIPack(
            kpi_pack_id=kpi_pack_id,
            name=kpi_pack.get("name"),
            description=kpi_pack.get("description"),
            sector=kpi_pack.get("sector"),
            linked_kpis=[new_kpi]
        )
        client_linked_kpis = ClientLinkedKPIs(
            client_id=client_id,
            kpi_packs=[new_pack]
        )
        insert_data = client_linked_kpis.model_dump(by_alias=True, exclude={"id"})

        # Apply sub KPI linkage if needed before saving
        if isinstance(linked_sub_kpi_ids, list) and len(linked_sub_kpi_ids) > 0:
            insert_data = add_sub_kpis(insert_data, kpi_pack_id, new_kpi.id, linked_sub_kpi_ids, linked_parent_kpi_ids)

        result = await client_kpis_collection.insert_one(insert_data)
        if result.acknowledged:
            audit_log = create_audit_log_model(
                action_type="Create",
                description=f"Created new KPI '{kpi_data.name}' for client {client_id}",
                changes=[ChangeDetail(field="kpi", new_value=kpi_data.name)],
                tenant_id=client_id,
                affected_entity="Client KPI",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))
        if not result.acknowledged:
            raise HTTPException(status_code=500, detail="Failed to create KPI")

    return BaseResponse(status=True, message="KPI created successfully.", data=None)


@router.get("/client/{client_id}/kpis", status_code=status.HTTP_200_OK)
async def get_client_kpis(
        client_id: int,
        kpi_pack_id: Optional[PyObjectId] = None,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Get all KPIs for a specific client."""
    client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
    if not client_kpis_doc:
        return BaseResponse(status=True, message=f"Client with id {client_id} not found", data=None)
    if kpi_pack_id:
        for pack in client_kpis_doc.get("kpi_packs", []):
            if PyObjectId(pack.get("kpi_pack_id")) == kpi_pack_id:
                return pack
        return BaseResponse(status=True, message=f"KPI Pack with id {kpi_pack_id} not found for client {client_id}", data=None)

    return client_kpis_doc.get("kpi_packs", [])


async def configurator_agent_data(agent_config, client_id, kpi_id, agents_collection, agents_config_collection):
    kpi_oid = PyObjectId(kpi_id)
    if agent_config is not None and agent_config.agent_names is not None:
        for agent_name in agent_config.agent_names:
            agent = await agents_collection.find_one({"name": agent_name})
            kpi_agent = KPIAgent(**agent)
            if kpi_agent:
                existing_config = await agents_config_collection.find_one(
                    {"tenant_id": client_id, "name": agent_name}
                )
                existing_agent_config = ClientAgentConfig(**existing_config) if existing_config else None
                if existing_agent_config:
                    await agents_config_collection.update_one(
                        {"_id": existing_agent_config.id, "tenant_id": existing_agent_config.tenant_id},
                        {"$addToSet": {"linked_kpi_ids": kpi_oid}}
                    )
                else:
                    new_config = ClientAgentConfig(
                        tenant_id=client_id,
                        name = kpi_agent.name,
                        description = kpi_agent.description,
                        display_name = kpi_agent.display_name,
                        status = kpi_agent.status,
                    )
                    await agents_config_collection.insert_one(new_config.model_dump(by_alias=True, exclude={"id"}))
                    agent_record = await agents_config_collection.find_one(
                        {"tenant_id": client_id, "name": agent_name}
                    )
                    if agent_record:
                        agent_config = ClientAgentConfig(**agent_record)
                        await agents_config_collection.update_one(
                            {"_id": agent_config.id, "tenant_id": agent_config.tenant_id},
                            {"$addToSet": {"linked_kpi_ids": kpi_oid}}
                        )


    else:
        pass


@router.put("/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}", status_code=status.HTTP_200_OK)
async def update_client_kpi(
        client_id: int,
        kpi_pack_id: PyObjectId,
        kpi_id: PyObjectId,
        update_data: ClientKPIUpdate,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        tenant_data_source_services_collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        agents_collection=Depends(get_agents_collection),
        agents_config_collection=Depends(get_agents_config_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Update a specific KPI for a client."""
    try:
        client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
        if not client_kpis_doc:
            raise HTTPException(status_code=404, detail=f"Client with id {client_id} not found")

        kpi_found = False
        pack_found = False
        existing_kpi_copy = None
        tenant_data_source_service_id = None
        kpis_linked_to_add: list[str] = []

        for pack in client_kpis_doc.get("kpi_packs", []):
            if not pack or not isinstance(pack, dict):
                continue
            if PyObjectId(pack.get("kpi_pack_id")) == kpi_pack_id:
                pack_found = True
                for i, kpi in enumerate(pack.get("linked_kpis", [])):
                    if not kpi or not isinstance(kpi, dict):
                        continue
                    if PyObjectId(kpi.get("_id")) == kpi_id:
                        kpi_found = True
                        existing_kpi_copy = copy.deepcopy(kpi)
                        kpi_model = ClientKPI(**kpi)
                        update_dict = update_data.model_dump(exclude_unset=True)

                        kpi_linkage = update_dict.get("kpi_linkage") or {}
                        linked_sub_kpi_ids = kpi_linkage.get("linked_sub_kpi_ids", [])
                        linked_parent_kpi_ids = kpi_linkage.get("linked_parent_kpi_ids", [])

                        if isinstance(linked_sub_kpi_ids, list) and len(linked_sub_kpi_ids) > 0:
                            kpi_linkage["is_parent_kpi"] = True
                        if isinstance(linked_parent_kpi_ids, list) and len(linked_parent_kpi_ids) > 0:
                            kpi_linkage["is_sub_kpi"] = True

                        if isinstance(linked_sub_kpi_ids, list) and isinstance(linked_parent_kpi_ids, list):
                            intersection = set(linked_sub_kpi_ids) & set(linked_parent_kpi_ids)
                            if intersection:
                                # update_dict["kpi_linkage"] = kpi.get("kpi_linkage", {})
                                return BaseResponse(
                                    status=False,
                                    message="Both linked_sub_kpi_ids and linked_parent_kpi_ids cannot have common KPI IDs.",
                                    data=None
                                )

                        if isinstance(linked_sub_kpi_ids, list) and len(linked_sub_kpi_ids) > 0:
                            client_kpis_doc = add_sub_kpis(client_kpis_doc, kpi_pack_id, kpi_id, linked_sub_kpi_ids, linked_parent_kpi_ids)

                        updated_kpi = kpi_model.model_copy(update=update_dict)
                        pack["linked_kpis"][i] = updated_kpi.model_dump(by_alias=True)
                        await configurator_agent_data(update_data.agent_config,
                                                      client_id,
                                                      kpi_id,
                                                      agents_collection,
                                                      agents_config_collection)
                        break
                if kpi_found:
                    break

        if not pack_found:
            raise HTTPException(status_code=404,
                                detail=f"KPI Pack with id {kpi_pack_id} not found for client {client_id}")

        if not kpi_found:
            raise HTTPException(status_code=404,
                                detail=f"KPI with id {kpi_id} not found in pack {kpi_pack_id} for client {client_id}")

        result = await client_kpis_collection.update_one(
            {"client_id": client_id},
            {"$set": {"kpi_packs": client_kpis_doc.get("kpi_packs", [])}}
        )

        calculation_logic = None
        for pack2 in client_kpis_doc.get("kpi_packs", []):
            if PyObjectId(pack2.get("kpi_pack_id")) == kpi_pack_id:
                for kpi2 in pack2.get("linked_kpis", []):
                    if PyObjectId(kpi2.get("_id")) == kpi_id:
                        calculation_logic = kpi2.get("calculation_logic")
                        break
                if kpi_found:
                    break

        service_id_in_calc, query_in_calc = get_valid_parsed_values(calculation_logic)

        processor = ASTProcessor(None)
        query = query_in_calc
        if not query or not service_id_in_calc:
            formula, fields, val = None, [], False
        else:
            try:
                formula = processor.process_ast_node(query)
                fields = processor.get_fields()
                val = duckdb_raw_data_manager.upsert_extracted_data(str(service_id_in_calc), fields)
            except Exception as e:
                formula, fields, val = None, [], False

        if val and service_id_in_calc:
            tenant_data_source_service_id = service_id_in_calc
            for pack1 in client_kpis_doc.get("kpi_packs", []):
                for kpi1 in pack1.get("linked_kpis", []):
                    calculation_logic1 = kpi1.get("calculation_logic")
                    service_id_in_calc1, query_in_calc1 = get_valid_parsed_values(calculation_logic1)
                    if service_id_in_calc1 and str(service_id_in_calc1) == str(service_id_in_calc):
                        kpis_linked_to_add.append(str(kpi1.get("_id")))

        if val and str(kpi_id) and client_id:
            await create_kpi_achieved_value_func(
                client_id,
                str(kpi_id),
                client_kpis_collection,
                kpi_achieved_value_collection
            )

        if kpis_linked_to_add:
            await tenant_data_source_services_collection.update_one(
                {"_id": PyObjectId(tenant_data_source_service_id)},
                {"$addToSet": {"raw_data_ids": {"$each": kpis_linked_to_add}}}
            )

        if result.modified_count > 0 and existing_kpi_copy:
            description, change_details = extract_changes(existing_kpi_copy, update_data.model_dump(exclude_unset=True),
                                                          existing_kpi_copy["name"])
            if description:
                actor_id = current_user.id
                actor_name = current_user.name
                actor_role_name = current_user.role_name
                actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
                audit_log = create_audit_log_model(
                    action_type="Update",
                    description=description,
                    changes=change_details,
                    tenant_id=client_id,
                    affected_entity="Client KPI",
                    actor=actor
                )
                await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        if result.modified_count == 0:
            return BaseResponse(status=True, message="Nothing to update anything in KPI data", data=None)

        return BaseResponse(status=True, message="KPI updated successfully.", data=None)
    except Exception as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}", status_code=status.HTTP_200_OK)
async def get_client_kpi(
        client_id: int,
        kpi_pack_id: PyObjectId,
        kpi_id: PyObjectId,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_pack_collection: AsyncIOMotorCollection = Depends(get_kpi_pack_collection),
        kpi_collection: AsyncIOMotorCollection = Depends(get_kpi_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific KPI for a client."""
    client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
    kpi_pack_doc = await kpi_pack_collection.find_one({"_id": kpi_pack_id})
    if not kpi_pack_doc:
        raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found")
    # kpi_doc = await kpi_collection.find_one({"_id": str(kpi_id)})
    # if not kpi_doc:
    #     raise HTTPException(status_code=404, detail=f"KPI with id {kpi_id} not found")
    if not client_kpis_doc:
        raise HTTPException(status_code=404, detail=f"Client with id {client_id} not found")

    kpi_packs = client_kpis_doc.get("kpi_packs") or []
    for pack in kpi_packs:
        if not pack or not isinstance(pack, dict):
            continue
        pack_id = pack.get("kpi_pack_id")
        if not pack_id:
            continue
        if PyObjectId(pack_id) == kpi_pack_id:
            linked_kpis = pack.get("linked_kpis") or []
            for kpi in linked_kpis:
                if not kpi or not isinstance(kpi, dict):
                    continue
                kpi_obj_id = kpi.get("_id")
                if not kpi_obj_id:
                    continue
                if PyObjectId(kpi_obj_id) == kpi_id:
                    return BaseResponse(
                        status=True,
                        message="KPI retrieved successfully.",
                        data=ClientKPI(**kpi)
                    )

    return BaseResponse(
        status=False,
        message=f"KPI not found with kpi_id {kpi_id} in pack {kpi_pack_id} for client {client_id}.",
        data=None
    )


@router.delete("/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}", status_code=status.HTTP_200_OK)
async def delete_client_kpi(
        client_id: int,
        kpi_pack_id: PyObjectId,
        kpi_id: PyObjectId,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Delete a specific KPI for a client."""
    client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
    if not client_kpis_doc:
        raise HTTPException(status_code=404, detail=f"Client with id {client_id} not found")

    pack_found = False
    kpi_found = False
    kpi_name_for_log = ""

    for pack in client_kpis_doc.get("kpi_packs", []):
        if PyObjectId(pack.get("kpi_pack_id")) == kpi_pack_id:
            pack_found = True
            for i, kpi in enumerate(pack.get("linked_kpis", [])):
                if PyObjectId(kpi.get("_id")) == kpi_id:
                    kpi_found = True
                    kpi_name_for_log = kpi.get("name", "Unknown KPI")
                    pack.get("linked_kpis").pop(i)
                    break
            if kpi_found:
                break

    if not pack_found:
        raise HTTPException(status_code=404, detail=f"KPI Pack with id {kpi_pack_id} not found for client {client_id}")

    if not kpi_found:
        raise HTTPException(status_code=404,
                            detail=f"KPI with id {kpi_id} not found in pack {kpi_pack_id} for client {client_id}")

    result = await client_kpis_collection.update_one(
        {"client_id": client_id},
        {"$set": {"kpi_packs": client_kpis_doc.get("kpi_packs", [])}}
    )

    if result.modified_count > 0:
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted Client KPI:{kpi_name_for_log} for client {client_id}",
            changes=[ChangeDetail(field=kpi_name_for_log, previous_value=f"Has {kpi_name_for_log}", new_value=f"{kpi_name_for_log} Removed")],
            tenant_id=client_id,
            affected_entity="Client KPI",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

    if result.modified_count == 0:
        raise HTTPException(status_code=500, detail="Failed to delete KPI")

    return BaseResponse(status=True, message="KPI deleted successfully.", data=None)

@router.get("/client/{client_id}", status_code=status.HTTP_200_OK)
async def get_valid_client_kpis(
        client_id: int,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    """Get all KPIs for a specific client."""
    client_kpis_doc = await client_kpis_collection.find_one({"client_id": client_id})
    if not client_kpis_doc:
        return BaseResponse(status=True, message=f"Client with id {client_id} not found", data=None)

    kpi_packs = []
    for pack in client_kpis_doc.get("kpi_packs", []):
        obj = {
            "kpi_pack_id": pack.get("kpi_pack_id"),
            "name": pack.get("name"),
            "description": pack.get("description"),
            "image_url": pack.get("image_url"),
            "sector": pack.get("sector"),
            "linked_kpis": []
        }
        for kpi in pack.get("linked_kpis", []):
            ownership_visibility = kpi.get("ownership_visibility") or {}
            include_dashboard = ownership_visibility.get("include_on_dashboard")
            if kpi is not None and kpi.get("status") == Status.COMPLETE and kpi.get("calculation_logic") and include_dashboard:
                calculation_logic = kpi.get("calculation_logic")
                service_id_in_calc, query_in_calc = get_valid_parsed_values(calculation_logic)
                if service_id_in_calc:
                    latest_doc = await kpi_achieved_value_collection.find_one(
                        {
                            "client": client_id,
                            "kpi_threshold": str(kpi.get("_id"))
                        },
                        sort=[("logged_at", -1)]  # -1 means descending order
                    )
                    achieved_value = latest_doc.get("logged_value") if latest_doc else None
                    is_valid_achieved_value = True if achieved_value is not None and achieved_value != 0 else False
                    if is_valid_achieved_value:
                        obj["linked_kpis"].append(kpi)
        kpi_packs.append(obj)
    return kpi_packs