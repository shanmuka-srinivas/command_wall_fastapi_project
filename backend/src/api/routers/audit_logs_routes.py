from fastapi import APIRouter, Depends, status, HTTPException
from fastapi.responses import JSONResponse
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.schemas.collection_deps import get_audit_logs_collection
from src.models.audit_logs import AuditLogs, CreateAuditLog
from src.models.base_response import BaseResponse
from src.models.base import PyObjectId
from motor.motor_asyncio import AsyncIOMotorCollection
from typing import Any
from bson import ObjectId

router = APIRouter()

def convert_objectid_to_str(obj: Any) -> Any:
    """Recursively convert ObjectIds to strings in dicts/lists."""
    if isinstance(obj, ObjectId):
        return str(obj)
    elif isinstance(obj, list):
        return [convert_objectid_to_str(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: convert_objectid_to_str(v) for k, v in obj.items()}
    return obj

@router.post("/create_audit_log", response_model=BaseResponse[AuditLogs], status_code=status.HTTP_201_CREATED)
async def create_audit_log(
    audit_log_payload: CreateAuditLog,
    db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Create a new audit log entry.
    """
    try:
        audit_log = AuditLogs(**audit_log_payload.model_dump())
        result = await db.insert_one(audit_log.model_dump(by_alias=True, exclude=["id"]))
        created_log = await db.find_one({"_id": result.inserted_id})
        return BaseResponse(
            status=True,
            message="Audit log created successfully",
            data=AuditLogs(**created_log),
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        )

@router.get("/get_audit_log/{audit_log_id}", response_model=BaseResponse[AuditLogs])
async def get_audit_log(
    audit_log_id: PyObjectId,
    db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get a single audit log entry by MongoDB ObjectId.
    """
    try:
        audit_log = await db.find_one({"_id": audit_log_id})
        if audit_log:
            return BaseResponse(
                status=True,
                message="Audit log found",
                data=AuditLogs(**audit_log),
            )
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=BaseResponse(status=False, message="Audit log not found", data=None).model_dump(),
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )


@router.get("/get_all_audit_logs/{tenant_id}", response_model=BaseResponse[dict])
async def get_all_audit_logs(
    tenant_id: int,
    page: int = 1,
    page_size: int = 10,
    db: AsyncIOMotorCollection = Depends(get_audit_logs_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get all audit log entries by tenant_id with pagination.
    """
    try:
        skip = (page - 1) * page_size
        query = {"tenant_id": tenant_id}
        total_entries = await db.count_documents(query)
        if total_entries == 0:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content=BaseResponse(
                    status=False,
                    message="No audit logs found",
                    data={"records": [], "total_entries": 0},
                ).model_dump(),
            )
        audit_logs_cursor = db.find(query).skip(skip).limit(page_size)
        paginated_logs = await audit_logs_cursor.to_list(length=page_size)
        records = []
        invalid_records = 0

        for log in paginated_logs:
            try:
                # Convert any ObjectIds deeply into strings
                clean_log = convert_objectid_to_str(log)
                record = AuditLogs(**clean_log)
                records.append(record)
            except Exception as parse_error:
                invalid_records += 1
                print(f"[WARN] Skipping invalid record: {parse_error}\nRecord: {log}")

        return BaseResponse(
            status=True,
            message=(
                f"Audit logs retrieved ({invalid_records} invalid records skipped)"
                if invalid_records
                else "Audit logs retrieved"
            ),
            data={"records": records, "total_entries": total_entries},
        )
    except Exception as e:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=BaseResponse(status=False, message=str(e), data=None).model_dump(),
        )