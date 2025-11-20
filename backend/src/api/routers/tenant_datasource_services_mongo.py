import io
import json
import re
import uuid
from typing import List
from datetime import datetime
import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form
from motor.motor_asyncio import AsyncIOMotorCollection
from pydantic import BaseModel

from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser
from authentication.datasource_auth import check_authentication
from connectors.bitrix24 import Bitrix24
from connectors.quickbooks import QuickBooks
from src.api.routers.kpi_achieved_router import create_kpi_achieved_value_func
from src.core.tenant_schemas import TenantDatasourceServiceCreate, TenantDatasourceServiceRead, \
    TenantDatasourceServiceUpdate, TenantDatasourceServicesResponseData, TenantDatasourceServicesBySourceResponse, \
    TenantSourceServices
from src.database.duckdb_raw_data import duckdb_raw_data_manager
from src.models.base import PyObjectId
from src.models.base_response import BaseResponse
from src.models.configure_api_models import Bitrix24Config, QuickBooksConfig
from src.models.tenant_mongo import TenantDatasourceServiceMongo
from src.schemas.collection_deps import get_tenant_data_source_services_collection, get_tenants_collection, \
    get_data_sources_collection, get_tenant_data_sources_collection, get_client_kpis_collection, \
    get_kpi_achieved_value_collection
from src.utils.utils import get_valid_parsed_values


class DataSyncRequest(BaseModel):
    tenant_id: int
    source_id: str


def serialize_dataframe_for_json(df: pd.DataFrame):
    """Convert DataFrame to a JSON-serializable list of records."""
    date_pattern = re.compile(
        r'^\s*(\d{1,4})[\/\-\.\s](\d{1,2})[\/\-\.\s](\d{1,4})(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?\s*$'
    )
    iso_pattern = re.compile(
        r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?$'
    )
    result = []
    for _, row in df.iterrows():
        record = {}
        for col in df.columns:
            # Normalize column name in the record (replacing special chars with underscores)
            normalized_col = col.lower().replace(' ', '_').replace('(', '_').replace(')', '_').replace('-', '_').replace('.', '_')
            val = row[col]
            # --- Handle missing values and NaNs safely ---
            if val is None or (isinstance(val, (float, np.generic)) and pd.isna(val)):
                record[normalized_col] = None
            elif isinstance(val, (pd.Timestamp, pd.Timedelta)):
                record[normalized_col] = str(val)
            # --- Detect and convert date-like strings ---
            elif isinstance(val, str) and (date_pattern.match(val) or iso_pattern.match(val)):
                try:
                    # Try multiple common date formats
                    for fmt in [
                        "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d",
                        "%d-%m-%Y", "%m-%d-%Y", "%Y-%m-%d",
                        "%d.%m.%Y", "%Y.%m.%d",
                        "%d %m %Y", "%Y %m %d",
                    ]:
                        try:
                            parsed_date = datetime.strptime(val.strip(), fmt)
                            record[normalized_col] = parsed_date.isoformat()
                            break
                        except ValueError:
                            continue
                    else:
                        # Fallback: let pandas try parsing
                        parsed_date = pd.to_datetime(val, errors="coerce")
                        record[normalized_col] = (
                            parsed_date.isoformat() if not pd.isna(parsed_date) else val
                        )
                except Exception:
                    record[normalized_col] = val
            # --- Handle pandas nullable integer and float dtypes ---
            elif pd.api.types.is_integer_dtype(type(val)) or isinstance(val, (np.integer,)):
                record[normalized_col] = int(val)
            elif pd.api.types.is_float_dtype(type(val)) or isinstance(val, (np.floating,)):
                record[normalized_col] = float(val)
            # --- Default: keep as-is if already JSON-safe ---
            else:
                record[normalized_col] = val
        result.append(record)
    return result


router = APIRouter(prefix="/tenant-datasource-services", tags=["Tenant-Data-Source-Services"])


# ✅ Create TenantDatasourceService
@router.post("/", response_model=BaseResponse[List[TenantDatasourceServiceRead]], status_code=status.HTTP_201_CREATED)
async def create_tenant_datasource_service(
        source_id: str = Form(...),
        tenant_id: int = Form(...),
        service_name: str = Form(None),
        sheet_name: str = Form(None),
        description: str = Form(None),
        file: UploadFile = File(None),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        tenants_collection: AsyncIOMotorCollection = Depends(get_tenants_collection),
        data_sources_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    # Parse schema_data from JSON string if provided

    # Create payload manually from form fields
    payload = TenantDatasourceServiceCreate(
        source_id=PyObjectId(source_id),
        tenant_id=tenant_id,
        service_name=service_name,
        sheet_name=sheet_name,
        description=description,
        schema_data={}
    )
    # Validate tenant
    tenant_doc = await tenants_collection.find_one({"tenant_id": payload.tenant_id})
    if not tenant_doc:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate data source
    source_doc = await data_sources_collection.find_one({"_id": payload.source_id})
    if not source_doc:
        raise HTTPException(status_code=404, detail="Data source not found")

    created_services = []

    if file is not None and file.size > 0:  # Only process file if it's provided and not empty
        content = await file.read()
        excel_file = io.BytesIO(content)

        try:
            xls = pd.ExcelFile(excel_file)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Failed to read Excel file: {str(e)}")

        for sheet_name in xls.sheet_names:
            current_service_name = payload.service_name if payload.service_name else sheet_name

            # Check for existing service
            existing_service_doc = await collection.find_one({
                "tenant_id": payload.tenant_id,
                "source_id": payload.source_id,
                "service_name": current_service_name,
            })

            df = pd.read_excel(xls, sheet_name=sheet_name)
            # Normalize column names: replace special characters with underscores
            df.columns = [col.lower().replace(' ', '_').replace('(', '_').replace(')', '_').replace('-', '_').replace('.', '_') for col in df.columns]
            current_schema = {}
            for col in df.columns:
                dtype = df[col].dtype
                if pd.api.types.is_integer_dtype(dtype):
                    current_schema[col] = "integer"
                elif pd.api.types.is_float_dtype(dtype):
                    current_schema[col] = "number"
                elif pd.api.types.is_bool_dtype(dtype):
                    current_schema[col] = "boolean"
                elif pd.api.types.is_datetime64_any_dtype(dtype):
                    current_schema[col] = "datetime"
                elif pd.api.types.is_string_dtype(dtype):
                    current_schema[col] = "string"
                else:
                    current_schema[col] = str(dtype)

            if existing_service_doc:
                # Service exists, validate schema and upload data
                if current_schema != existing_service_doc.get("schema_data", {}):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Schema mismatch for existing service '{current_service_name}'. Expected: {existing_service_doc.get('schema_data', {})}, Uploaded: {current_schema}"
                    )
                service_to_link = existing_service_doc
            else:
                # Service does not exist, create a new one
                tenant_ds_service = TenantDatasourceServiceMongo(
                    source_id=payload.source_id,
                    tenant_id=payload.tenant_id,
                    service_name=current_service_name,
                    sheet_name=sheet_name,
                    schema_data=current_schema,
                    description=payload.description
                )
                result = await collection.insert_one(tenant_ds_service.model_dump(by_alias=True, exclude=["id"]))
                created_service = await collection.find_one({"_id": result.inserted_id})
                created_services.append(created_service)
                service_to_link = created_service

            # Store raw data in DuckDB
            data_payload = serialize_dataframe_for_json(df)
            service_id_str = str(service_to_link["_id"])

            # Generate a unique ID for the raw data record
            raw_data_id = str(uuid.uuid4())

            duckdb_raw_data_manager.insert_raw_data(
                data_id=raw_data_id,
                tenant_id=payload.tenant_id,
                tenant_datasource_service_id=service_id_str,
                data_payload=data_payload,
                raw_file_content=content,
                extracted_data=data_payload,
                data_hash=None,  # Could be computed based on content
                processing_status="completed"
            )

            # Update the service document to include the raw data ID
            await collection.update_one(
                {"_id": service_to_link["_id"]},
                {"$addToSet": {"raw_data_ids": raw_data_id}}
            )

            # Refresh the service document to include updated raw_data_ids
            # Only update the service in the list if it was newly created (not existing)
            if not existing_service_doc:
                # Find and replace the service in the created_services list with updated version
                for i, service in enumerate(created_services):
                    if service["_id"] == service_to_link["_id"]:
                        updated_service = await collection.find_one({"_id": service_to_link["_id"]})
                        created_services[i] = updated_service
                        break
    else:
        # No file provided, create service based on payload schema_data only
        current_service_name = payload.service_name if payload.service_name else "default_service"

        # Check for existing service
        existing_service_doc = await collection.find_one({
            "tenant_id": payload.tenant_id,
            "source_id": payload.source_id,
            "service_name": current_service_name,
        })

        if existing_service_doc:
            if payload.schema_data and payload.schema_data != existing_service_doc.get("schema_data", {}):
                raise HTTPException(
                    status_code=400,
                    detail=f"Schema mismatch for existing service '{current_service_name}'. Expected: {existing_service_doc.get('schema_data', {})}, Provided: {payload.schema_data}"
                )
            # Just return the existing service if no file is provided
            created_services.append(existing_service_doc)
        else:
            # Create a new service with the provided schema_data
            tenant_ds_service = TenantDatasourceServiceMongo(
                source_id=payload.source_id,
                tenant_id=payload.tenant_id,
                service_name=current_service_name,
                sheet_name=payload.sheet_name,
                schema_data=payload.schema_data or {},
                description=payload.description
            )
            result = await collection.insert_one(tenant_ds_service.model_dump(by_alias=True, exclude=["id"]))
            created_service = await collection.find_one({"_id": result.inserted_id})
            created_services.append(created_service)

    # Convert created services to the expected response format
    response_services = []
    for service_doc in created_services:
        # Get the source name for the service
        data_source = await data_sources_collection.find_one({'_id': PyObjectId(service_doc["source_id"])})
        source_name = data_source.get('source_name', 'Unknown Source') if data_source else 'Unknown Source'
        
        response_services.append(
            TenantDatasourceServiceRead(
                id=service_doc["_id"],
                source_id=service_doc["source_id"],
                tenant_id=service_doc["tenant_id"],
                source_name=source_name,
                service_name=service_doc.get("service_name"),
                sheet_name=service_doc.get("sheet_name"),
                schema_data=service_doc.get("schema_data"),
                description=service_doc.get("description"),
                created_at=service_doc.get("created_at"),
                updated_at=service_doc.get("updated_at"),
                raw_data_ids=service_doc.get("raw_data_ids", [])
            )
        )

    message = "Tenant Data Source Services processed successfully"
    if file is None or file.size == 0:
        message = "Tenant Data Source Services created/updated without file upload"

    return BaseResponse(
        status=True,
        message=message,
        data=response_services
    )


# ✅ Get all TenantDatasourceServices
@router.get("/", response_model=BaseResponse[TenantDatasourceServicesResponseData])
async def get_all_tenant_datasource_services(
        page: int = 1,
        page_size: int = 10,
        tenant_id: int = Query(None, description="Filter by tenant ID"),
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user),
):
    # Calculate skip value for pagination
    skip = (page - 1) * page_size

    # Build query based on optional tenant_id filter
    query = {}
    if tenant_id is not None:
        query["tenant_id"] = tenant_id

    # Get total count for the query
    total_count = await collection.count_documents(query)
    client_kpis_docs = await client_kpis_collection.find({"client_id": tenant_id}).to_list(length=1000)
    # Get the paginated results
    cursor = collection.find(query).skip(skip).limit(page_size)
    services = []
    async for service in cursor:
        # Create the base service object from the MongoDB document
        service_obj = TenantDatasourceServiceRead(**service)
        
        # Fetch the data source to get the source_name
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service_obj.source_id)})
        if data_source:
            # Create a new service object with the source_name
            service_dict = service.copy()
            service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
            service_dict['is_active'] = data_source.get('is_active')
            service_dict['kpis_linked'] = 0
            # Find KPIs linked to this specific service (by service id)
            for doc in client_kpis_docs:
                for pack in doc.get("kpi_packs", []):
                    for kpi in pack.get("linked_kpis", []):
                        calculation_logic = kpi.get("calculation_logic")

                        # Handle potential JSON string that might be double-encoded
                        try:
                            parsed_calculation = json.loads(calculation_logic)
                            # Handle case where calculation_logic is a stringified JSON object
                            if isinstance(parsed_calculation, str):
                                parsed_calculation = json.loads(parsed_calculation)
                        except (json.JSONDecodeError, TypeError):
                            # If it's not valid JSON, skip this KPI
                            continue

                        # Check if the service_id in the calculation matches this service
                        service_id_in_calc = parsed_calculation.get("service_id") if isinstance(parsed_calculation,
                                                                                                dict) else None
                        if service_id_in_calc and str(service_id_in_calc) == str(service.get("_id")):
                            service_dict['kpis_linked'] += 1
            services.append(TenantDatasourceServiceRead(**service_dict))
        else:
            # If data source is not found, set as Unknown Source
            service_dict = service.copy()
            service_dict['source_name'] = 'Unknown Source'
            service_dict['kpis_linked'] = 0
            services.append(TenantDatasourceServiceRead(**service_dict))

    return BaseResponse(
        status=True,
        message=f"Tenant Data Source Services retrieved successfully",
        data=TenantDatasourceServicesResponseData(
            services=services,
            total_entries=total_count
        )
    )


# ✅ Get all TenantDatasourceServices grouped by source_name
@router.get("/by-source", response_model=BaseResponse[TenantDatasourceServicesBySourceResponse], tags=["Tenant-Data-Source-Services"])
async def get_all_tenant_datasource_services_grouped(
        page: int = 1,
        page_size: int = 1000,  # Large default size for grouped results
        tenant_id: int = Query(None, description="Filter by tenant ID"),
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user),
):
    # Build query based on optional tenant_id filter
    query = {}
    if tenant_id is not None:
        query["tenant_id"] = tenant_id

    # Get all results (no pagination for grouped response)
    cursor = collection.find(query)
    services = []
    client_kpis_docs = await client_kpis_collection.find({"client_id": tenant_id}).to_list(length=1000)
    async for service in cursor:
        # Get the source name for each service
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service["source_id"])})
        service_dict = service.copy()
        if data_source:
            service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
            service_dict['is_active'] = data_source.get('is_active')
            service_dict['kpis_linked'] = 0

            # Find KPIs linked to this specific service (by service id)
            for doc in client_kpis_docs:
                for pack in doc.get("kpi_packs", []):
                    for kpi in pack.get("linked_kpis", []):
                        calculation_logic = kpi.get("calculation_logic")

                        # Handle potential JSON string that might be double-encoded
                        try:
                            parsed_calculation = json.loads(calculation_logic)
                            # Handle case where calculation_logic is a stringified JSON object
                            if isinstance(parsed_calculation, str):
                                parsed_calculation = json.loads(parsed_calculation)
                        except (json.JSONDecodeError, TypeError):
                            # If it's not valid JSON, skip this KPI
                            continue

                        # Check if the service_id in the calculation matches this service
                        service_id_in_calc = parsed_calculation.get("service_id") if isinstance(parsed_calculation,
                                                                                                dict) else None
                        if service_id_in_calc and str(service_id_in_calc) == str(service.get("_id")):
                            service_dict['kpis_linked'] += 1
        else:
            service_dict['source_name'] = 'Unknown Source'
            service_dict['kpis_linked'] = 0
        services.append(TenantDatasourceServiceRead(**service_dict))

    # Group services by source_id to create the response format
    source_groups = {}
    for service in services:
        source_key = str(service.source_id)
        if source_key not in source_groups:
            source_groups[source_key] = {
                'source_id': service.source_id,
                'source_name': service.source_name or 'Unknown Source',
                'services': []
            }
        source_groups[source_key]['services'].append(service)

    # Convert to list of TenantSourceServices
    source_services_list = []
    for source_data in source_groups.values():
        source_services_list.append(TenantSourceServices(
            source_id=source_data['source_id'],
            source_name=source_data['source_name'],
            services=source_data['services']
        ))

    return BaseResponse(
        status=True,
        message="Tenant Data Source Services retrieved and grouped by source successfully",
        data=TenantDatasourceServicesBySourceResponse(
            sources=source_services_list
        )
    )


# ✅ Get TenantDatasourceService by ID
@router.get("/{service_id}", response_model=BaseResponse[TenantDatasourceServiceRead], status_code=200)
async def get_tenant_datasource_service_by_id(
        service_id: PyObjectId,
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    service = await collection.find_one({"_id": service_id})
    if not service:
        # Return empty response with 200 status instead of 404
        return BaseResponse(
            status=True,
            message="Tenant Data Source Service not found",
            data=None
        )
    # Get the source name for the service
    data_source = await data_source_collection.find_one({'_id': PyObjectId(service["source_id"])})
    service_dict = service.copy()
    if data_source:
        service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
    else:
        service_dict['source_name'] = 'Unknown Source'
    return BaseResponse(
        status=True,
        message="Tenant Data Source Service retrieved successfully",
        data=TenantDatasourceServiceRead(**service_dict)
    )


# ✅ Get all Services for a Tenant
@router.get("/tenant/{tenant_id}", response_model=BaseResponse[List[TenantDatasourceServiceRead]])
async def get_tenant_datasource_services_by_tenant(
        tenant_id: int,
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    cursor = collection.find({"tenant_id": tenant_id})
    services = []
    async for service in cursor:
        # Get the source name for each service
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service["source_id"])})
        service_dict = service.copy()
        if data_source:
            service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
        else:
            service_dict['source_name'] = 'Unknown Source'
        services.append(TenantDatasourceServiceRead(**service_dict))
    return BaseResponse(
        status=True,
        message="Tenant Data Source Services retrieved successfully",
        data=services
    )


# ✅ Get all Services for a Tenant grouped by source_name
@router.get("/tenant/{tenant_id}/by-source", response_model=BaseResponse[TenantDatasourceServicesBySourceResponse])
async def get_tenant_datasource_services_by_tenant_grouped(
        tenant_id: int,
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        current_user: AuthUser = Depends(get_current_user),
):
    client_kpis_docs = await client_kpis_collection.find({"client_id": tenant_id}).to_list(length=1000)
    cursor = collection.find({"tenant_id": tenant_id})
    services = []
    async for service in cursor:
        # Get the source name for each service
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service["source_id"])})
        service_dict = service.copy()
        if data_source:
            service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
            service_dict['is_active'] = data_source.get('is_active')
            service_dict['kpis_linked'] = 0
            
            # Find KPIs linked to this specific service (by service id)
            for doc in client_kpis_docs:
                for pack in doc.get("kpi_packs", []):
                    for kpi in pack.get("linked_kpis", []):
                        calculation_logic = kpi.get("calculation_logic")
                        
                        # Handle potential JSON string that might be double-encoded
                        try:
                            parsed_calculation = json.loads(calculation_logic)
                            # Handle case where calculation_logic is a stringified JSON object
                            if isinstance(parsed_calculation, str):
                                parsed_calculation = json.loads(parsed_calculation)
                        except (json.JSONDecodeError, TypeError):
                            # If it's not valid JSON, skip this KPI
                            continue

                        # Check if the service_id in the calculation matches this service
                        service_id_in_calc = parsed_calculation.get("service_id") if isinstance(parsed_calculation, dict) else None
                        if service_id_in_calc and str(service_id_in_calc) == str(service.get("_id")):
                            service_dict['kpis_linked'] += 1

        else:
            service_dict['source_name'] = 'Unknown Source'
            service_dict['kpis_linked'] = 0
        services.append(TenantDatasourceServiceRead(**service_dict))

    # Group services by source_id to create the response format
    source_groups = {}
    for service in services:
        source_key = str(service.source_id)
        if source_key not in source_groups:
            source_groups[source_key] = {
                'source_id': service.source_id,
                'source_name': service.source_name or 'Unknown Source',
                'services': []
            }
        source_groups[source_key]['services'].append(service)

    # Convert to list of TenantSourceServices
    source_services_list = []
    for source_data in source_groups.values():
        source_services_list.append(TenantSourceServices(
            source_id=source_data['source_id'],
            source_name=source_data['source_name'],
            services=source_data['services']
        ))

    return BaseResponse(
        status=True,
        message="Tenant Data Source Services retrieved and grouped by source successfully",
        data=TenantDatasourceServicesBySourceResponse(
            sources=source_services_list
        )
    )


# ✅ Get all Services for a DataSource
@router.get("/datasource/{source_id}", response_model=BaseResponse[List[TenantDatasourceServiceRead]])
async def get_tenant_datasource_services_by_source(
        source_id: PyObjectId,
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    cursor = collection.find({"source_id": source_id})
    services = []
    async for service in cursor:
        # Get the source name for each service
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service["source_id"])})
        service_dict = service.copy()
        if data_source:
            service_dict['source_name'] = data_source.get('source_name', 'Unknown Source')
        else:
            service_dict['source_name'] = 'Unknown Source'
        services.append(TenantDatasourceServiceRead(**service_dict))
    return BaseResponse(
        status=True,
        message="Tenant Data Source Services retrieved successfully",
        data=services
    )


# ✅ Update TenantDatasourceService by ID
@router.put("/{service_id}", response_model=BaseResponse[TenantDatasourceServiceRead])
async def update_tenant_datasource_service(
        service_id: PyObjectId,
        payload: TenantDatasourceServiceUpdate,
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=400, detail="No update data provided")

    update_data["updated_at"] = {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}

    updated_service = await collection.find_one_and_update(
        {"_id": service_id},
        {"$set": update_data},
        return_document=True
    )
    if not updated_service:
        raise HTTPException(status_code=404, detail="Tenant Data Source Service not found")

    return BaseResponse(
        status=True,
        message="Tenant Data Source Service updated successfully",
        data=TenantDatasourceServiceRead(**updated_service)
    )


# ✅ Update Raw Data References for a Service
@router.put("/{service_id}/raw-data-references", response_model=BaseResponse[TenantDatasourceServiceRead])
async def update_raw_data_references(
        service_id: PyObjectId,
        raw_data_ids: List[str],
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    updated_service = await collection.find_one_and_update(
        {"_id": service_id},
        {"$set": {"raw_data_ids": raw_data_ids,
                  "updated_at": {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}}},
        return_document=True
    )
    if not updated_service:
        raise HTTPException(status_code=404, detail="Tenant Data Source Service not found")

    return BaseResponse(
        status=True,
        message="Raw data references updated successfully",
        data=TenantDatasourceServiceRead(**updated_service)
    )


# ✅ Add Raw Data Reference to a Service
@router.post("/{service_id}/raw-data-references/{raw_data_id}",
             response_model=BaseResponse[TenantDatasourceServiceRead])
async def add_raw_data_reference(
        service_id: PyObjectId,
        raw_data_id: str,
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    updated_service = await collection.find_one_and_update(
        {"_id": service_id},
        {"$addToSet": {"raw_data_ids": raw_data_id},
         "$set": {"updated_at": {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}}},
        return_document=True
    )
    if not updated_service:
        raise HTTPException(status_code=404, detail="Tenant Data Source Service not found")

    return BaseResponse(
        status=True,
        message="Raw data reference added successfully",
        data=TenantDatasourceServiceRead(**updated_service)
    )


# ✅ Remove Raw Data Reference from a Service
@router.delete("/{service_id}/raw-data-references/{raw_data_id}",
               response_model=BaseResponse[TenantDatasourceServiceRead])
async def remove_raw_data_reference(
        service_id: PyObjectId,
        raw_data_id: str,
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    updated_service = await collection.find_one_and_update(
        {"_id": service_id},
        {"$pull": {"raw_data_ids": raw_data_id},
         "$set": {"updated_at": {"$date": {"$numberLong": str(int(__import__('time').time() * 1000))}}}},
        return_document=True
    )
    if not updated_service:
        raise HTTPException(status_code=404, detail="Tenant Data Source Service not found")

    return BaseResponse(
        status=True,
        message="Raw data reference removed successfully",
        data=TenantDatasourceServiceRead(**updated_service)
    )


# ✅ Delete TenantDatasourceService by ID
@router.delete("/{service_id}", response_model=BaseResponse, status_code=status.HTTP_200_OK)
async def delete_tenant_datasource_service(
        service_id: PyObjectId,
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    # First, find the service to get its details before deletion
    service = await collection.find_one({"_id": service_id})
    if not service:
        raise HTTPException(status_code=404, detail="Tenant Data Source Service not found")

    # Delete associated raw data from DuckDB
    service_id_str = str(service_id)
    with duckdb_raw_data_manager.get_connection() as duckdb_con:
        # Delete raw data records associated with this service
        duckdb_con.execute("""
            DELETE FROM raw_data 
            WHERE tenant_datasource_service_id = ?
        """, [service_id_str])

    # Now delete the service from MongoDB
    result = await collection.delete_one({"_id": service_id})
    
    return BaseResponse(status=True, message="Tenant Data Source Service and associated raw data deleted successfully")


@router.post("/data_sync", response_model=BaseResponse[List[TenantDatasourceServiceRead]])
async def data_sync(
        data_sync_request: DataSyncRequest,
        data_source_collection: AsyncIOMotorCollection = Depends(get_data_sources_collection),
        kpi_achieved_value_collection: AsyncIOMotorCollection = Depends(get_kpi_achieved_value_collection),
        client_kpis_collection: AsyncIOMotorCollection = Depends(get_client_kpis_collection),
        collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection),
        current_user: AuthUser = Depends(get_current_user)
):
    tenant_id = data_sync_request.tenant_id
    source_id = data_sync_request.source_id

    # Get MongoDB collections
    tenants_collection = get_tenants_collection()
    data_sources_collection = get_data_sources_collection()
    tenant_data_sources_collection = get_tenant_data_sources_collection()

    # Validate tenant in MongoDB
    tenant_doc = await tenants_collection.find_one({"tenant_id": tenant_id})
    if not tenant_doc:
        raise HTTPException(status_code=404, detail="Tenant not found")

    # Validate data source in MongoDB
    data_source_doc = await data_sources_collection.find_one({"_id": PyObjectId(source_id)})
    if not data_source_doc:
        raise HTTPException(status_code=404, detail="Data source not found")

    # Fetch TenantDataSource in MongoDB
    tenant_datasource_doc = await tenant_data_sources_collection.find_one({
        "tenant_id": tenant_id,
        "source_id": str(source_id)
    })

    if not tenant_datasource_doc:
        raise HTTPException(status_code=404, detail="TenantDataSource not found for the given tenant and source")

    # Initialize connection and config services
    connection = None
    expected_services = []  # List of expected service names from config

    source_name = data_source_doc["source_name"]
    config = None
    if source_name == "Bitrix24":
        config = Bitrix24Config.from_tenant_config(tenant_datasource_doc.get("configuration", {}))
        connection = Bitrix24(configurator=config)
        expected_services = config.services
    elif source_name == "QuickBooks":
        config = QuickBooksConfig(**tenant_datasource_doc.get("configuration", {}))
        connection = QuickBooks(configurator=config)
        expected_services = config.services
    elif source_name == "Google Sheets":
        # Handle if needed, but currently pass
        pass
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported data source: {source_name}")

    auth_required_sources = {"QuickBooks"}
    val = True
    if config and source_name in auth_required_sources:
        base_url = None
        if source_name == "QuickBooks":
            base_url = f"https://sandbox-quickbooks.api.intuit.com/v3/company/{config.company_id}"

        val = await check_authentication(config, base_url, tenant_data_sources_collection,source_id)

        if val:
            updated_tenant_ds = await tenant_data_sources_collection.find_one({
                "tenant_id": tenant_id,
                "source_id": source_id
            })
            if source_name == "QuickBooks" and updated_tenant_ds and updated_tenant_ds.get("configuration"):
                config = QuickBooksConfig(**updated_tenant_ds["configuration"])
                connection = QuickBooks(configurator=config)

    fetched_data = []
    if connection and val:
        fetched_data = connection.get_data()  # Assume returns list of {service, status, data, ...}

    created_or_updated_services = []

    for item in fetched_data:
        service_name = item.get("service")
        fetch_status = item.get("status")
        data = item.get("data")
        print(item)
        # Skip if not successful or service not in expected config
        if fetch_status != "success" or not service_name or service_name not in expected_services:
            continue

        if not data:
            continue

        # Convert to DataFrame and normalize columns
        df = pd.DataFrame.from_records(data)
        # Normalize column names: replace special characters with underscores
        df.columns = [col.lower().replace(' ', '_').replace('(', '_').replace(')', '_').replace('-', '_').replace('.', '_') for col in df.columns]

        # Infer schema
        current_schema = {}
        for col in df.columns:
            dtype = df[col].dtype
            if pd.api.types.is_integer_dtype(dtype):
                current_schema[col] = "integer"
            elif pd.api.types.is_float_dtype(dtype):
                current_schema[col] = "number"
            elif pd.api.types.is_bool_dtype(dtype):
                current_schema[col] = "boolean"
            elif pd.api.types.is_datetime64_any_dtype(dtype):
                current_schema[col] = "datetime"
            elif pd.api.types.is_string_dtype(dtype):
                current_schema[col] = "string"
            else:
                current_schema[col] = str(dtype)

        # Check if service already exists in MongoDB
        existing_service_doc = await collection.find_one({
            "tenant_id": int(tenant_id),
            "source_id": str(source_id),
            "service_name": service_name,
        })

        if existing_service_doc:
            if current_schema != existing_service_doc.get("schema_data", {}):
                raise HTTPException(
                    status_code=400,
                    detail=f"Schema mismatch for service '{service_name}'. "
                           f"Expected: {existing_service_doc.get('schema_data', {})}, Got: {current_schema}"
                )

            # Update the existing service with new schema if needed
            await collection.update_one(
                {"_id": existing_service_doc["_id"]},
                {"$set": {"schema_data": current_schema}}
            )

            service_doc_to_use = await collection.find_one({"_id": existing_service_doc["_id"]})
        else:
            # Create new service using TenantDatasourceServiceMongo model
            new_service = TenantDatasourceServiceMongo(
                source_id=PyObjectId(source_id),
                tenant_id=int(tenant_id),
                service_name=service_name,
                sheet_name=service_name,  # Consider if this is always appropriate
                schema_data=current_schema,
                description=item.get("description", ""),
                raw_data_ids=[]
            )
            result = await collection.insert_one(new_service.model_dump(by_alias=True, exclude=["id"]))
            service_doc_to_use = await collection.find_one({"_id": result.inserted_id})

        created_or_updated_services.append(service_doc_to_use)

        # Store raw data in DuckDB
        data_payload = serialize_dataframe_for_json(df)

        # Use the correct service ID format for DuckDB
        service_id_for_duckdb = str(service_doc_to_use["_id"])

        # Store in DuckDB using the manager
        val1 = duckdb_raw_data_manager.insert_raw_data(
            tenant_id=int(tenant_id),
            tenant_datasource_service_id=service_id_for_duckdb,
            data_payload=data_payload,
            processing_status="completed"
        )
        kpi_id = None
        client_kpis_docs = await client_kpis_collection.find({"client_id": tenant_id}).to_list(length=1000)
        for doc1 in client_kpis_docs:
            for pack1 in doc1.get("kpi_packs", []):
                for kpi in pack1.get("linked_kpis", []):
                    calculation_logic = kpi.get("calculation_logic")
                    service_id_in_calc, query_in_calc = get_valid_parsed_values(calculation_logic)
                    if service_id_in_calc and str(service_id_in_calc) == str(service_id_for_duckdb):
                        kpi_id = str(kpi.get("_id"))
                        break
        if val1 and kpi_id and tenant_id:
            await create_kpi_achieved_value_func(
                tenant_id,
                kpi_id,
                client_kpis_collection,
                kpi_achieved_value_collection
            )

    # Convert MongoDB documents to the expected response format
    response_data = []
    for service_doc in created_or_updated_services:
        # Get the source name for the service
        data_source = await data_source_collection.find_one({'_id': PyObjectId(service_doc["source_id"])})
        source_name = data_source.get('source_name', 'Unknown Source') if data_source else 'Unknown Source'
        
        response_data.append(
            TenantDatasourceServiceRead(
                id=service_doc["_id"],
                source_id=service_doc["source_id"],
                tenant_id=service_doc["tenant_id"],
                source_name=source_name,
                service_name=service_doc.get("service_name"),
                sheet_name=service_doc.get("sheet_name"),
                schema_data=service_doc.get("schema_data"),
                description=service_doc.get("description"),
                created_at=service_doc.get("created_at"),
                updated_at=service_doc.get("updated_at"),
                raw_data_ids=service_doc.get("raw_data_ids", [])
            )
        )

    return BaseResponse(
        status=True,
        message="Data sync completed successfully",
        data=response_data
    )
#
#
# # Route to rename raw_data_ids field to kpis_linked in TenantDatasourceServiceMongo documents
# @router.post("/rename_raw_data_ids_to_kpis_linked",
#              response_model=BaseResponse,
#              status_code=status.HTTP_200_OK,
#              tags=["Migration"])
# async def rename_raw_data_ids_to_kpis_linked(
#     collection: AsyncIOMotorCollection = Depends(get_tenant_data_source_services_collection)
# ):
#     """
#     Migration route to rename raw_data_ids field to kpis_linked in all TenantDatasourceServiceMongo documents.
#     This route updates existing documents by copying the raw_data_ids values to a new kpis_linked field,
#     then removes the old raw_data_ids field.
#     """
#     try:
#         # Find all documents that have the raw_data_ids field
#         async for document in collection.find({"raw_data_ids": {"$exists": True}}):
#             # Get the raw_data_ids value
#             raw_data_ids = document.get("raw_data_ids", [])
#
#             # Update the document by setting kpis_linked and removing raw_data_ids
#             await collection.update_one(
#                 {"_id": document["_id"]},
#                 {
#                     "$set": {"kpis_linked": raw_data_ids},
#                     "$unset": {"raw_data_ids": ""}
#                 }
#             )
#
#         return BaseResponse(
#             status=True,
#             message="Successfully renamed raw_data_ids field to kpis_linked for all documents",
#             data={"message": "Field rename operation completed"}
#         )
#     except Exception as e:
#         raise HTTPException(
#             status_code=500,
#             detail=f"Error renaming field: {str(e)}"
#         )
