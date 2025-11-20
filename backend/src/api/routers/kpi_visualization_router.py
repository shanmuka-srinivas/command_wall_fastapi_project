from unittest import result
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import PyMongoError

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.audit_logs import AuditActor
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.kpi_visualization import (
    KPITemplate,
    KPICard,
    KPIWidget,
    KPITemplateCreate,
    KPITemplateUpdate,
    KPICardCreate,
    KPICardUpdate,
    KPIWidgetCreate,
    KPIWidgetUpdate,
)
from src.schemas.collection_deps import (
    get_kpi_template_collection,
    get_kpi_card_collection,
    get_kpi_widget_collection,
    get_audit_logs_collection
)
from src.utils.utils import create_audit_log_model, extract_changes, ChangeDetail

router = APIRouter()


# KPITemplate CRUD
@router.post("/templates", response_model=BaseResponse[KPITemplate])
async def create_kpi_template(
    kpi_template: KPITemplateCreate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        kpi_template_doc = KPITemplate(**kpi_template.model_dump())
        result = await collection.insert_one(kpi_template_doc.model_dump(by_alias=True, exclude=["id"]))
        created_template = await collection.find_one({"_id": result.inserted_id})
        
        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created KPI Template: {created_template['name']}",
            changes=[ChangeDetail(field=created_template['name'], new_value=f"New KPI Template: {created_template['name']}")],
            tenant_id=created_template['client_id'],
            affected_entity="KPI Template",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Template created successfully.",
            data=KPITemplate(**created_template),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get("/templates", response_model=BaseResponse[dict])
async def get_all_kpi_templates(
    client_id: int = 0,
    page: int = 1,
    page_size: int = 10,
    collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        skip = (page - 1) * page_size
        total_count = await collection.count_documents({"client_id": client_id})
        templates = await collection.find(
            {"client_id": client_id}
        ).skip(skip).limit(page_size).to_list(page_size)
        return BaseResponse(
            status=True,
            message="KPI Templates retrieved successfully.",
            data={
                "items": [KPITemplate(**t) for t in templates],
                "total_entries": total_count,
            },
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/templates/{template_id}", response_model=BaseResponse[KPITemplate], status_code=200)
async def get_kpi_template(
    template_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        template = await collection.find_one({"_id": template_id})
        if template is None:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message="KPI Template not found",
                data=None
            )
        return BaseResponse(
            status=True,
            message="KPI Template retrieved successfully.",
            data=KPITemplate(**template),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.put("/templates/{template_id}", response_model=BaseResponse[KPITemplate])
async def update_kpi_template(
    template_id: PyObjectId,
    kpi_template: KPITemplateUpdate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        existing_template = await collection.find_one({"_id": template_id})
        if existing_template is None:
            raise HTTPException(status_code=404, detail="KPI Template not found")

        update_data = kpi_template.model_dump(exclude_unset=True)
        updated_template = await collection.find_one_and_update(
            {"_id": template_id},
            {"$set": update_data},
            return_document=True,
        )
        if updated_template is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="KPI Template not found"
            )

        description, change_details = extract_changes(existing_template, update_data, updated_template['name'])
        if description:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="Update",
                description=description,
                changes=change_details,
                tenant_id=updated_template['client_id'],
                affected_entity="KPI Template",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Template updated successfully.",
            data=KPITemplate(**updated_template),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.delete("/templates/{template_id}", response_model=BaseResponse)
async def delete_kpi_template(
    template_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        template_to_delete = await collection.find_one({"_id": template_id})
        if template_to_delete is None:
            raise HTTPException(status_code=404, detail="KPI Template not found")

        result = await collection.delete_one({"_id": template_id})
        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="KPI Template not found"
            )

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted KPI Template: {template_to_delete['name']}",
            changes=[ChangeDetail(field=template_to_delete['name'], previous_value=f"Has {template_to_delete['name']}", new_value=f"{template_to_delete['name']} Removed")],
            tenant_id=template_to_delete['client_id'],
            affected_entity="KPI Template",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="KPI Template deleted successfully.")
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

# KPICard CRUD
@router.post("/cards", response_model=BaseResponse[KPICard])
async def create_kpi_card(
    template_id: PyObjectId,
    kpi_card: KPICardCreate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        template = await template_collection.find_one({"_id": template_id})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found")

        kpi_card_doc = KPICard(**kpi_card.model_dump())
        result = await collection.insert_one(kpi_card_doc.model_dump(by_alias=True, exclude=["id"]))
        created_card = await collection.find_one({"_id": result.inserted_id})

        await template_collection.update_one(
            {"_id": template_id},
            {"$push": {"linked_cards": created_card["_id"]}}
        )

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created KPI Card: {created_card['card_name']} in template {template['name']}",
            changes=[ChangeDetail(field=created_card['card_name'], new_value=f"New Card: {created_card['card_name']}")],
            tenant_id=template['client_id'],
            affected_entity="KPI Card",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Card created successfully.",
            data=KPICard(**created_card),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get("/cards", response_model=BaseResponse[list[KPICard]])
async def get_all_kpi_cards(
    collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        cards = await collection.find().to_list(100)
        return BaseResponse(
            status=True,
            message="KPI Cards retrieved successfully.",
            data=[KPICard(**c) for c in cards],
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/cards/{card_id}", response_model=BaseResponse[KPICard])
async def get_kpi_card(
    card_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    current_user: AuthUser = Depends(get_current_user)

):
    try:
        card = await collection.find_one({"_id": card_id})
        if card is None:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message="KPI Card not found",
                data=None
            )

        return BaseResponse(
            status=True,
            message="KPI Card retrieved successfully.",
            data=KPICard(**card),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get("/{template_id}/cards",response_model=BaseResponse[dict])
async def get_kpi_cards_of_template(
        template_id: PyObjectId,
        page: int = 1,
        page_size: int = 10,
        collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
        template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
        current_user: AuthUser = Depends(get_current_user)
    ):
        try:
            template = await template_collection.find_one({"_id": template_id}) if template_id else None
            if not template:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="KPI Template not found"
                )
            card_ids = template.get("linked_cards", [])
            if not card_ids:
                return BaseResponse(
                    status=True,
                    message="No KPI Cards linked to this template.",
                    data={"items": [], "total_entries": 0},
                )
            skip = (page - 1) * page_size
            total_count = len(card_ids)
            paginated_ids = card_ids[skip:skip + page_size]
            cards = await collection.find({"_id": {"$in": paginated_ids}}).to_list(page_size)
            return BaseResponse(
                status=True,
                message="KPI Cards retrieved successfully.",
                data={
                    "items": [KPICard(**card) for card in cards],
                    "total_entries": total_count,
                },
            )
        except PyMongoError as e:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.put("/cards/{card_id}", response_model=BaseResponse[KPICard])
async def update_kpi_card(
    card_id: PyObjectId,
    kpi_card: KPICardUpdate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        existing_card = await collection.find_one({"_id": card_id})
        if not existing_card:
            raise HTTPException(status_code=404, detail="KPI Card not found")

        template = await template_collection.find_one({"linked_cards": card_id})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found for the card")

        update_data = kpi_card.model_dump(exclude_unset=True)
        updated_card = await collection.find_one_and_update(
            {"_id": card_id},
            {"$set": update_data},
            return_document=True,
        )

        description, change_details = extract_changes(existing_card, update_data, existing_card['card_name'])
        if description:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="Update",
                description=description,
                changes=change_details,
                tenant_id=template['client_id'],
                affected_entity="KPI Card",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Card updated successfully.",
            data=KPICard(**updated_card),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.delete("/cards/{card_id}", response_model=BaseResponse)
async def delete_kpi_card(
    card_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        card_to_delete = await collection.find_one({"_id": card_id})
        if not card_to_delete:
            raise HTTPException(status_code=404, detail="KPI Card not found")

        template = await template_collection.find_one({"linked_cards": card_id})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found for the card")

        await template_collection.update_one(
            {"_id": template["_id"]},
            {"$pull": {"linked_cards": card_id}}
        )

        result = await collection.delete_one({"_id": card_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="KPI Card not found during deletion")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted KPI Card: {card_to_delete['card_name']}",
            changes=[ChangeDetail(field=card_to_delete['card_name'], previous_value=f"Has {card_to_delete['card_name']}", new_value=f"{card_to_delete['card_name']} Removed")],
            tenant_id=template['client_id'],
            affected_entity="KPI Card",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="KPI Card deleted successfully.")
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

# KPIWidget CRUD
@router.post("/widgets", response_model=BaseResponse[KPIWidget])
async def create_kpi_widget(
    card_id: PyObjectId,
    kpi_widget: KPIWidgetCreate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    card_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        card = await card_collection.find_one({"_id": card_id})
        if not card:
            raise HTTPException(status_code=404, detail="Parent card not found")

        template = await template_collection.find_one({"linked_cards": card_id})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found for the card")

        kpi_widget_doc = KPIWidget(**kpi_widget.model_dump())
        result = await collection.insert_one(kpi_widget_doc.model_dump(by_alias=True, exclude=["id"], exclude_unset=True))
        created_widget = await collection.find_one({"_id": result.inserted_id})

        await card_collection.update_one(
            {"_id": card_id},
            {"$push": {"linked_widgets": created_widget["_id"]}}
        )

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Create",
            description=f"Created KPI Widget: {created_widget['widget_name']} in card {card['card_name']}",
            changes=[ChangeDetail(field=created_widget['widget_name'], new_value=f"New Widget: {created_widget['widget_name']}")],
            tenant_id=template['client_id'],
            affected_entity="KPI Widget",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Widget created successfully.",
            data=KPIWidget(**created_widget),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.get("/widgets", response_model=BaseResponse[list[KPIWidget]])
async def get_all_kpi_widgets(
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        widgets = await collection.find().to_list(100)
        return BaseResponse(
            status=True,
            message="KPI Widgets retrieved successfully.",
            data=[KPIWidget(**w) for w in widgets],
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))
@router.get("/{card_id}/widgets",response_model=BaseResponse[dict])
async def get_all_kpi_widgets_of_card(
    card_id: PyObjectId = None,
    page: int = 1,
    page_size: int = 10,
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    card_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        card = await card_collection.find_one({"_id": card_id}) if card_id else None
        widget_ids = card.get("linked_widgets", []) if card else []
        if not widget_ids:
            return BaseResponse(
                status=True,
                message="No KPI Widgets linked to this card.",
                data={"items": [], "total_entries": 0},
            )
        skip = (page - 1) * page_size
        total_count = len(widget_ids)
        paginated_ids = widget_ids[skip:skip + page_size]
        widgets = await collection.find({"_id": {"$in": paginated_ids}}).to_list(page_size)
        return BaseResponse(
            status=True,
            message="KPI Widgets retrieved successfully.",
            data={
                "items": [KPIWidget(**w) for w in widgets],
                "total_entries": total_count,
            },
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/widgets/{widget_id}", response_model=BaseResponse[KPIWidget])
async def get_kpi_widget(
    widget_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        widget = await collection.find_one({"_id": widget_id})
        if widget is None:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message="KPI Widget not found",
                data=None
            )
        return BaseResponse(
            status=True,
            message="KPI Widget retrieved successfully.",
            data=KPIWidget(**widget),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.put("/widgets/{widget_id}", response_model=BaseResponse[KPIWidget])
async def update_kpi_widget(
    widget_id: PyObjectId,
    kpi_widget: KPIWidgetUpdate = Body(...),
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    card_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        existing_widget = await collection.find_one({"_id": widget_id})
        if not existing_widget:
            raise HTTPException(status_code=404, detail="KPI Widget not found")

        card = await card_collection.find_one({"linked_widgets": widget_id})
        if not card:
            raise HTTPException(status_code=404, detail="Parent card not found for the widget")

        template = await template_collection.find_one({"linked_cards": card["_id"]})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found for the card")

        update_data = kpi_widget.model_dump(exclude_unset=True)
        updated_widget = await collection.find_one_and_update(
            {"_id": widget_id},
            {"$set": update_data},
            return_document=True,
        )

        description, change_details = extract_changes(existing_widget, update_data, existing_widget['widget_name'])
        if description:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role_name = current_user.role_name
            actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
            audit_log = create_audit_log_model(
                action_type="Update",
                description=description,
                changes=change_details,
                tenant_id=template['client_id'],
                affected_entity="KPI Widget",
                actor=actor
            )
            await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(
            status=True,
            message="KPI Widget updated successfully.",
            data=KPIWidget(**updated_widget),
        )
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))

@router.delete("/widgets/{widget_id}", response_model=BaseResponse)
async def delete_kpi_widget(
    widget_id: PyObjectId,
    collection: AsyncIOMotorCollection = Depends(get_kpi_widget_collection),
    card_collection: AsyncIOMotorCollection = Depends(get_kpi_card_collection),
    template_collection: AsyncIOMotorCollection = Depends(get_kpi_template_collection),
    audit_db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    try:
        widget_to_delete = await collection.find_one({"_id": widget_id})
        if not widget_to_delete:
            raise HTTPException(status_code=404, detail="KPI Widget not found")

        card = await card_collection.find_one({"linked_widgets": widget_id})
        if not card:
            raise HTTPException(status_code=404, detail="Parent card not found for the widget")

        template = await template_collection.find_one({"linked_cards": card["_id"]})
        if not template:
            raise HTTPException(status_code=404, detail="Parent template not found for the card")

        await card_collection.update_one(
            {"_id": card["_id"]},
            {"$pull": {"linked_widgets": widget_id}}
        )

        result = await collection.delete_one({"_id": widget_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="KPI Widget not found during deletion")

        actor_id = current_user.id
        actor_name = current_user.name
        actor_role_name = current_user.role_name
        actor = AuditActor(id=actor_id, name=actor_name, role=actor_role_name)
        audit_log = create_audit_log_model(
            action_type="Delete",
            description=f"Deleted KPI Widget: {widget_to_delete['widget_name']}",
            changes=[ChangeDetail(field=widget_to_delete['widget_name'], previous_value=f"Has {widget_to_delete['widget_name']}", new_value=f"{widget_to_delete['widget_name']} Removed")],
            tenant_id=template['client_id'],
            affected_entity="KPI Widget",
            actor=actor
        )
        await audit_db.insert_one(audit_log.model_dump(by_alias=True, exclude={"id"}))

        return BaseResponse(status=True, message="KPI Widget deleted successfully.")
    except PyMongoError as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))