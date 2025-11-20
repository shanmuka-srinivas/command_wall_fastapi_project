import json
from datetime import datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection
from pymongo.errors import PyMongoError
from starlette import status

from src.api.routers.kpi_compute_router import _compute_kpi_internal
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from src.models.base_response import BaseResponse
from src.models.kpi_achieved_value import KPIAchievedValueCreate, KPIAchievedValue
from src.schemas.collection_deps import get_client_kpis_collection, get_kpi_achieved_value_collection
from src.utils.utils import get_valid_parsed_values

router = APIRouter()

@router.post(path="/", status_code=status.HTTP_201_CREATED)
async def create_kpi_achieved_value(
        req_body: KPIAchievedValueCreate,
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    try:
        now = datetime.utcnow()
        formatted_date = now.strftime("%Y-%m-%d")

        # Fetch all client KPI data (for this client)
        client_kpis_docs = await client_kpis_collection.find({"client_id": req_body.client_id}).to_list(length=1000)
        all_client_kpis = []

        # Flatten out all kpis from nested kpi_packs
        for doc in client_kpis_docs:
            for pack in doc.get("kpi_packs", []):
                for kpi in pack.get("linked_kpis", []):
                    all_client_kpis.append(kpi)

        matched_kpi = next(
            (k for k in all_client_kpis if str(k.get("_id")) == str(req_body.kpi_threshold)), None
        )

        if not matched_kpi:
            raise HTTPException(status_code=404, detail="No KPI matched to the provided KPI Threshold value")

        date_val = formatted_date
        kpi_name = matched_kpi.get("name", "")
        unit = matched_kpi.get("unit", "")
        frequency = matched_kpi.get("frequency", "")
        kpi_threshold = req_body.kpi_threshold
        client = req_body.client_id
        logged_at = now

        calculation_logic = matched_kpi.get("calculation_logic")
        if not calculation_logic:
            achieved_value = None
        else:
            try:
                parsed = json.loads(calculation_logic)
                # Handle double-encoded JSON
                if isinstance(parsed, str):
                    parsed = json.loads(parsed)  # decode again
                if not isinstance(parsed, dict):
                    raise ValueError("Expected a dictionary after JSON parsing")
                service_id = parsed.get("service_id")
                query = parsed.get("query")
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                print(f"Failed to parse calculation_logic: {calculation_logic}, error: {e}")
                achieved_value = None
            else:
                if service_id and query is not None:
                    payload = {
                        "query": query,
                        "service_id": str(service_id)
                    }
                    achieved_value = _compute_kpi_internal(json.dumps(payload))
                else:
                    achieved_value = None

        kpi_achieved_doc = KPIAchievedValue(
            date=date_val,
            kpi_name=kpi_name,
            logged_value=achieved_value if achieved_value else 0.0,
            unit=unit,
            frequency=frequency,
            kpi_threshold=kpi_threshold,
            client=client,
            logged_at=logged_at,
            visited=[]
        )
        insert_result = await kpi_achieved_value_collection.insert_one(kpi_achieved_doc.model_dump(by_alias=True, exclude_none=True))
        kpi_achieved_doc.id = insert_result.inserted_id
        if not insert_result.inserted_id:
            raise HTTPException(status_code=500, detail="Failed to insert KPI achieved value record")
        return BaseResponse(
            status=True,
            message="Successfully Created KPI Achieved Value",
            data=kpi_achieved_doc,
        )

    except HTTPException:
        raise  # re-raise known HTTP errors unchanged

    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    except Exception as e:
        # Catch-all for unexpected errors
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.get(path="/", status_code=status.HTTP_200_OK)
async def get_all_kpi_achieved_values(
    client_id: int | None = None,
    kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Fetch all KPI achieved values.
    Optionally filter by `client_id`.
    """
    try:
        query = {}
        if client_id is not None:
            query["client"] = client_id

        docs = await kpi_achieved_value_collection.find(query).to_list(length=1000)

        # Convert ObjectId to string
        for doc in docs:
            if "_id" in doc:
                doc["_id"] = str(doc["_id"])

        return BaseResponse(
            status=True,
            message="Successfully fetched KPI Achieved Values",
            data=docs,
        )

    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.get(path="/{id}", status_code=status.HTTP_200_OK)
async def get_kpi_achieved_value(
    id: str,
    kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Get a single KPI achieved value by its MongoDB ObjectId.
    """
    try:
        if not ObjectId.is_valid(id):
            raise HTTPException(status_code=400, detail="Invalid ID format")

        doc = await kpi_achieved_value_collection.find_one({"_id": ObjectId(id)})

        if not doc:
            # Return empty response with 200 status instead of 404
            return BaseResponse(
                status=True,
                message="KPI Achieved Value not found",
                data=None
            )

        # Convert ObjectId to string
        doc["_id"] = str(doc["_id"])

        return BaseResponse(
            status=True,
            message="Successfully fetched KPI Achieved Value",
            data=doc,
        )

    except HTTPException:
        raise
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")



@router.delete(path="/{id}", status_code=status.HTTP_200_OK)
async def delete_kpi_achieved_value(
    id: str,
    kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Delete a KPI achieved value document by ID.
    """
    try:
        if not ObjectId.is_valid(id):
            raise HTTPException(status_code=400, detail="Invalid ID format")

        result = await kpi_achieved_value_collection.delete_one({"_id": ObjectId(id)})

        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="KPI Achieved Value not found")

        return BaseResponse(
            status=True,
            message=f"Successfully deleted KPI Achieved Value with id={id}",
        )
    except HTTPException:
        raise
    except PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

async def create_kpi_achieved_value_func(
        client_id: int,
        kpi_threshold: str,
        client_kpis_collection: AsyncIOMotorCollection,
        kpi_achieved_value_collection: AsyncIOMotorCollection
):
    try:
        now = datetime.utcnow()
        formatted_date = now.strftime("%Y-%m-%d")

        client_kpis_docs = await client_kpis_collection.find({"client_id": client_id}).to_list(length=1000)
        all_client_kpis = []

        for doc in client_kpis_docs:
            for pack in doc.get("kpi_packs", []):
                for kpi in pack.get("linked_kpis", []):
                    all_client_kpis.append(kpi)

        matched_kpi = next((k for k in all_client_kpis if str(k.get("_id")) == str(kpi_threshold)), None)

        if not matched_kpi:
            print("No KPI matched to the provided KPI Threshold value")

        date_val = formatted_date
        kpi_name = matched_kpi.get("name", "")
        unit = matched_kpi.get("unit", "")
        frequency = matched_kpi.get("frequency", "")
        logged_at = now

        calculation_logic = matched_kpi.get("calculation_logic")
        if not calculation_logic:
            achieved_value = None
        else:
            service_id_in_calc, query_in_calc = get_valid_parsed_values(calculation_logic)

            if service_id_in_calc and query_in_calc is not None:
                payload = {"query": query_in_calc, "service_id": str(service_id_in_calc)}
                achieved_value = _compute_kpi_internal(json.dumps(payload))
            else:
                achieved_value = None

        kpi_achieved_doc = KPIAchievedValue(
            date=date_val,
            kpi_name=kpi_name,
            logged_value=achieved_value if achieved_value else 0.0,
            unit=unit,
            frequency=frequency,
            kpi_threshold=kpi_threshold,
            client=client_id,
            logged_at=logged_at,
            visited=[]
        )

        insert_result = await kpi_achieved_value_collection.insert_one(
            kpi_achieved_doc.model_dump(by_alias=True, exclude_none=True)
        )
        kpi_achieved_doc.id = insert_result.inserted_id

        if not insert_result.inserted_id:
            print("Failed to insert KPI achieved value record")

        return BaseResponse(
            status=True,
            message="Successfully Created KPI Achieved Value",
            data=kpi_achieved_doc,
        )

    except HTTPException:
        print("HTTP Exception occurred")
    except PyMongoError as e:
        print(f"Database error: {str(e)}")
    except Exception as e:
        print(f"Internal Server Error: {str(e)}")