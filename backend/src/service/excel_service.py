import hashlib
import logging
import re
from datetime import datetime
from io import BytesIO
from typing import Dict, List, Any, Optional
from uuid import uuid4

import pandas as pd
from fastapi import UploadFile, HTTPException
from motor.motor_asyncio import AsyncIOMotorCollection

from ..database.duckdb_raw_data import duckdb_raw_data_manager
from ..models.tenant_mongo import TenantMongo, DataSourceMongo

logger = logging.getLogger(__name__)


class ExcelService:
    def __init__(self, tenants_collection: AsyncIOMotorCollection, 
                 data_sources_collection: AsyncIOMotorCollection):
        self.tenants_collection = tenants_collection
        self.data_sources_collection = data_sources_collection

    def clean_column_names(self, columns: List[str]) -> List[str]:
        """Clean column names for consistency"""
        cleaned = []
        for col in columns:
            if pd.isna(col):
                cleaned.append('unnamed_column')
            else:
                # Remove special characters and spaces
                clean_name = re.sub(r'[^\w\s]', '', str(col))
                clean_name = re.sub(r'\s+', '_', clean_name.strip())
                cleaned.append(clean_name.lower())
        return cleaned

    def generate_file_hash(self, file_content: bytes) -> str:
        """Generate MD5 hash for file content"""
        return hashlib.md5(file_content).hexdigest()

    def convert_dataframe_to_json(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Convert DataFrame to JSON-serializable format"""
        records = []
        for index, row in df.iterrows():
            record = {}
            for col, value in row.items():
                if pd.isna(value):
                    record[col] = None
                elif isinstance(value, (pd.Timestamp, datetime)):
                    record[col] = value.isoformat()
                elif isinstance(value, (pd.Int64Dtype, pd.Float64Dtype)):
                    record[col] = float(value) if pd.notna(value) else None
                else:
                    record[col] = str(value)
            records.append(record)
        return records

    async def get_or_create_tenant(self, tenant_name: str) -> int:
        """Get existing tenant or create new one in MongoDB, return tenant_id"""
        # Find tenant by name in MongoDB
        existing_tenant = await self.tenants_collection.find_one({"tenant_name": tenant_name})
        
        if existing_tenant:
            return existing_tenant["tenant_id"]
        else:
            # Find the next available tenant_id to avoid conflicts
            max_tenant = await self.tenants_collection.find_one(sort=[("tenant_id", -1)])
            next_tenant_id = (max_tenant["tenant_id"] + 1) if max_tenant else 1
            
            tenant_mongo = TenantMongo(
                tenant_id=next_tenant_id,
                tenant_name=tenant_name,
                is_active=True
            )
            
            result = await self.tenants_collection.insert_one(tenant_mongo.model_dump(by_alias=True, exclude=["id"]))
            new_tenant = await self.tenants_collection.find_one({"_id": result.inserted_id})
            
            return new_tenant["tenant_id"]

    async def get_or_create_data_source(self, source_name: str, source_type: str = "EXCEL") -> PyObjectId:
        """Get existing data source or create new one in MongoDB, return source_id (PyObjectId)"""
        # Find data source by name in MongoDB
        existing_source = await self.data_sources_collection.find_one({"source_name": source_name})
        
        if existing_source:
            return existing_source["_id"]
        else:
            source_mongo = DataSourceMongo(
                source_name=source_name,
                source_type=source_type,
                is_active=True
            )
            
            result = await self.data_sources_collection.insert_one(source_mongo.model_dump(by_alias=True, exclude=["id"]))
            new_source = await self.data_sources_collection.find_one({"_id": result.inserted_id})
            
            return new_source["_id"]

    def check_existing_file_data(self, tenant_id: int, file_hash: str):
        """Check if file data already exists based on hash in DuckDB"""
        # Get all data for the tenant
        tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Filter by file hash (this would require looking into the payload structure)
        matching_data = []
        for data_item in tenant_data:
            payload = data_item.get('data_payload', {})
            # Look for file_hash in the payload
            if isinstance(payload, dict):
                file_info = payload.get('file_info', {})
                if file_info.get('file_hash') == file_hash:
                    matching_data.append(data_item)
            elif isinstance(payload, list):
                # If it's a list of records, check each record
                for record in payload:
                    if isinstance(record, dict):
                        file_info = record.get('file_info', {})
                        if file_info.get('file_hash') == file_hash:
                            matching_data.append(data_item)
        
        return matching_data if matching_data else None

    async def get_or_create_tenant_datasource_service(self, tenant_id: int, datasource_id: PyObjectId, service_name: str, 
                                                      tenant_data_source_services_collection: AsyncIOMotorCollection) -> PyObjectId:
        """Get existing tenant datasource service or create new one in MongoDB, return service_id (PyObjectId)"""
        # Find service by tenant_id and datasource_id in MongoDB
        existing_service = await tenant_data_source_services_collection.find_one({
            "tenant_id": tenant_id,
            "source_id": datasource_id
        })
        
        if existing_service:
            return existing_service["_id"]
        else:
            service_mongo = TenantDatasourceServiceMongo(
                source_id=datasource_id,
                tenant_id=tenant_id,
                service_name=service_name,
                schema_data={}  # Empty schema initially
            )
            
            result = await tenant_data_source_services_collection.insert_one(service_mongo.model_dump(by_alias=True, exclude=["id"]))
            new_service = await tenant_data_source_services_collection.find_one({"_id": result.inserted_id})
            
            return new_service["_id"]

    async def process_excel_file(self, file: UploadFile, tenant_name: str, 
                                 tenant_data_source_services_collection: AsyncIOMotorCollection) -> Dict[str, Any]:
        """Process Excel file and store data in multi-tenant structure using DuckDB"""
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="File must be Excel format")

        try:
            # Read file content
            file_content = await file.read()  # Use async read
            file_size = len(file_content)
            file_hash = self.generate_file_hash(file_content)

            # Get or create tenant from MongoDB
            tenant_id = await self.get_or_create_tenant(tenant_name)

            # Check if file already exists for this tenant (in DuckDB)
            existing_data = self.check_existing_file_data(tenant_id, file_hash)
            if existing_data:
                # Return early if data already exists
                return {
                    "status": "already_exists",
                    "message": "File already processed for this tenant",
                    "tenant_id": str(tenant_id),
                    "data_count": len(existing_data),
                    "uploaded_at": existing_data[0].get('created_timestamp', datetime.utcnow()).isoformat() if existing_data else None
                }

            # Read Excel file
            excel_file = pd.ExcelFile(BytesIO(file_content))

            processed_sheets = []
            total_records_inserted = 0
            batch_id = str(uuid4())  # Convert to string for consistency

            for sheet_name in excel_file.sheet_names:
                try:
                    # Read sheet
                    df = pd.read_excel(excel_file, sheet_name=sheet_name)

                    # Skip empty sheets
                    if df.empty:
                        continue

                    # Clean column names
                    original_columns = df.columns.tolist()
                    df.columns = self.clean_column_names(original_columns)

                    # Remove completely empty rows
                    df = df.dropna(how='all')

                    if len(df) == 0:
                        continue

                    # Convert to JSON format
                    sheet_records = self.convert_dataframe_to_json(df)

                    if not sheet_records:
                        continue

                    # Create data source for this sheet in MongoDB
                    data_source_id = await self.get_or_create_data_source(
                        f"{file.filename}_{sheet_name}",
                        "EXCEL"
                    )

                    # Create tenant datasource service in MongoDB
                    tenant_datasource_service_id = await self.get_or_create_tenant_datasource_service(
                        tenant_id,
                        data_source_id,
                        f"{file.filename}_{sheet_name}",
                        tenant_data_source_services_collection
                    )

                    # Store each record as RawData in DuckDB
                    for record_index, record in enumerate(sheet_records):
                        # Add metadata to each record
                        enhanced_payload = {
                            "file_info": {
                                "original_filename": file.filename,
                                "file_hash": file_hash,
                                "file_size": file_size,
                                "sheet_name": sheet_name,
                                "record_index": record_index,
                                "total_records_in_sheet": len(sheet_records),
                                "column_mapping": {
                                    "original_columns": original_columns,
                                    "cleaned_columns": df.columns.tolist()
                                }
                            },
                            "data": record,
                            "batch_id": batch_id
                        }

                        # Generate a unique data_id for DuckDB
                        raw_data_id = str(uuid4())
                        
                        # Store raw data in DuckDB
                        duckdb_raw_data_manager.insert_raw_data(
                            data_id=raw_data_id,
                            tenant_id=tenant_id,
                            tenant_datasource_service_id=str(tenant_datasource_service_id),  # Convert ObjectId to string
                            data_payload=enhanced_payload,
                            data_hash=file_hash,
                            processing_status="processed"
                        )

                    total_records_inserted += len(sheet_records)
                    processed_sheets.append({
                        "sheet_name": sheet_name,
                        "records_count": len(sheet_records),
                        "columns": df.columns.tolist(),
                        "tenant_datasource_service_id": str(tenant_datasource_service_id)
                    })

                except Exception as e:
                    logger.warning(f"Error processing sheet '{sheet_name}': {str(e)}")
                    continue

            if not processed_sheets:
                raise HTTPException(status_code=400, detail="No valid data found in Excel file")

            return {
                "status": "success",
                "tenant_id": str(tenant_id),
                "tenant_name": tenant_name,
                "file_name": file.filename,
                "file_size": file_size,
                "file_hash": file_hash,
                "batch_id": batch_id,
                "total_sheets_processed": len(processed_sheets),
                "total_records_inserted": total_records_inserted,
                "sheets_info": processed_sheets,
                "uploaded_at": datetime.utcnow().isoformat()
            }

        except Exception as e:
            logger.error(f"Error processing Excel file: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Error processing file: {str(e)}")

    async def get_tenant_files(self, tenant_name: str, skip: int = 0, limit: int = 100) -> Dict[str, Any]:
        """Get all files processed for a tenant from DuckDB"""
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})

        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all data for the tenant from DuckDB
        all_tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Group by batch_id to identify unique files
        unique_files = {}
        for data_item in all_tenant_data:
            payload = data_item.get('data_payload', {})
            if isinstance(payload, dict):
                file_info = payload.get("file_info", {})
                batch_id = payload.get("batch_id")
                
                if batch_id not in unique_files:
                    unique_files[batch_id] = {
                        "batch_id": batch_id,
                        "filename": file_info.get("original_filename"),
                        "file_hash": file_info.get("file_hash"),
                        "file_size": file_info.get("file_size"),
                        "uploaded_at": data_item.get('created_timestamp', datetime.utcnow()).isoformat(),
                        "sheets": set(),
                        "total_records": 0
                    }

                sheet_name = file_info.get("sheet_name")
                if sheet_name:
                    unique_files[batch_id]["sheets"].add(sheet_name)
                unique_files[batch_id]["total_records"] += 1

        # Convert sets to lists and limit results
        files_list = []
        for file_data in list(unique_files.values())[skip:skip + limit]:
            file_data["sheets"] = list(file_data["sheets"])
            files_list.append(file_data)

        return {
            "tenant_name": tenant_name,
            "tenant_id": str(tenant_id),
            "total_files": len(files_list),
            "files": files_list
        }

    async def get_file_data_by_batch(self, tenant_name: str, batch_id: str) -> Dict[str, Any]:
        """Get all data for a specific file batch from DuckDB"""
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})

        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all data for the tenant from DuckDB
        all_tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Filter by batch_id
        batch_data = []
        for data_item in all_tenant_data:
            payload = data_item.get('data_payload', {})
            if isinstance(payload, dict) and payload.get('batch_id') == batch_id:
                batch_data.append(data_item)

        if not batch_data:
            raise HTTPException(status_code=404, detail="File batch not found")

        # Group by sheets
        sheets_data = {}
        file_info = None

        for data in batch_data:
            payload = data.get('data_payload', {})
            if not file_info:
                file_info = payload.get("file_info", {})

            sheet_name = payload.get("file_info", {}).get("sheet_name")
            record_data = payload.get("data", {})

            if sheet_name not in sheets_data:
                sheets_data[sheet_name] = []

            sheets_data[sheet_name].append({
                "data_id": data['data_id'],
                "record": record_data,
                "created_at": data.get('created_timestamp', datetime.utcnow()).isoformat()
            })

        return {
            "tenant_name": tenant_name,
            "batch_id": batch_id,
            "file_info": file_info,
            "sheets": sheets_data,
            "total_records": len(batch_data)
        }

    async def get_sheet_data(self, tenant_name: str, batch_id: str, sheet_name: str) -> List[Dict[str, Any]]:
        """Get data from specific sheet of a file batch from DuckDB"""
        # Note: This method might be complex to implement with DuckDB since it does 
        # complex JSON operations that are better handled by SQL databases
        # For this example, we'll implement a simplified version that filters in Python
        
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})
        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all data for the tenant from DuckDB
        all_tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Filter by batch_id and sheet_name
        sheet_data = []
        for data_item in all_tenant_data:
            payload = data_item.get('data_payload', {})
            if (isinstance(payload, dict) and 
                payload.get('batch_id') == batch_id and 
                payload.get('file_info', {}).get('sheet_name') == sheet_name):
                sheet_data.append(data_item)

        if not sheet_data:
            raise HTTPException(status_code=404, detail="Sheet data not found")

        # Sort by record_index if available
        sheet_data.sort(key=lambda x: x.get('data_payload', {}).get('file_info', {}).get('record_index', 0))

        return [
            {
                "data_id": data_item['data_id'],
                "record": data_item.get('data_payload', {}).get("data", {}),
                "record_index": data_item.get('data_payload', {}).get("file_info", {}).get("record_index"),
                "created_at": data_item.get('created_timestamp', datetime.utcnow()).isoformat()
            }
            for data_item in sheet_data
        ]

    async def search_tenant_data(self, tenant_name: str, search_term: str, batch_id: Optional[str] = None) -> Dict[str, Any]:
        """Search data across tenant's files in DuckDB"""
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})
        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all data for the tenant from DuckDB
        all_tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Filter by batch_id if provided
        if batch_id:
            filtered_data = []
            for data_item in all_tenant_data:
                payload = data_item.get('data_payload', {})
                if isinstance(payload, dict) and payload.get('batch_id') == batch_id:
                    filtered_data.append(data_item)
            all_tenant_data = filtered_data

        results = []
        for data_item in all_tenant_data:
            payload = data_item.get('data_payload', {})
            record_data = payload.get("data", {})

            # Check if search term exists in any column value
            match_found = False
            if isinstance(record_data, dict):
                for value in record_data.values():
                    if value and search_term.lower() in str(value).lower():
                        match_found = True
                        break
            elif isinstance(record_data, str):
                # If record_data is a string, check directly
                if search_term.lower() in record_data.lower():
                    match_found = True

            if match_found:
                results.append({
                    "data_id": data_item['data_id'],
                    "batch_id": payload.get("batch_id"),
                    "file_info": payload.get("file_info", {}),
                    "record": record_data,
                    "created_at": data_item.get('created_timestamp', datetime.utcnow()).isoformat()
                })

        return {
            "tenant_name": tenant_name,
            "search_term": search_term,
            "batch_id": batch_id,
            "total_matches": len(results),
            "results": results
        }

    async def delete_file_batch(self, tenant_name: str, batch_id: str) -> Dict[str, str]:
        """Delete all data for a specific file batch from DuckDB"""
        # Note: DuckDB doesn't have a direct way to delete records by criteria
        # In a real implementation, you might need to implement this differently
        # For now, this is a placeholder that indicates the limitation
        
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})
        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all data for the tenant from DuckDB
        all_tenant_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)
        
        # Filter by batch_id to identify records to delete
        to_delete = []
        for data_item in all_tenant_data:
            payload = data_item.get('data_payload', {})
            if isinstance(payload, dict) and payload.get('batch_id') == batch_id:
                to_delete.append(data_item['data_id'])

        if not to_delete:
            raise HTTPException(status_code=404, detail="File batch not found")

        # Get filename from first record
        first_payload = all_tenant_data[0].get('data_payload', {})
        filename = first_payload.get("file_info", {}).get("original_filename", "Unknown")

        # In a real implementation, you would need to restructure DuckDB data to allow deletion
        # For now, we'll just return a message indicating that deletion is not implemented
        return {
            "message": f"Deletion of file batch '{filename}' (batch_id: {batch_id}) would be handled by database maintenance procedures",
            "records_to_delete": len(to_delete),
            "note": "Direct deletion from DuckDB not supported in this implementation. Use maintenance procedures."
        }

    async def get_tenant_statistics(self, tenant_name: str) -> Dict[str, Any]:
        """Get statistics for a tenant from DuckDB"""
        # Get tenant from MongoDB
        tenant_doc = await self.tenants_collection.find_one({"tenant_name": tenant_name})

        if not tenant_doc:
            raise HTTPException(status_code=404, detail="Tenant not found")

        tenant_id = tenant_doc["tenant_id"]

        # Get all raw data for tenant from DuckDB
        raw_data = duckdb_raw_data_manager.get_raw_data_by_tenant(tenant_id)

        # Calculate statistics
        unique_batches = set()
        unique_files = set()
        total_sheets = set()

        for data in raw_data:
            payload = data.get('data_payload', {})
            batch_id = payload.get("batch_id")
            file_hash = payload.get("file_info", {}).get("file_hash")
            sheet_name = payload.get("file_info", {}).get("sheet_name")

            if batch_id:
                unique_batches.add(batch_id)
            if file_hash:
                unique_files.add(file_hash)
            if sheet_name:
                total_sheets.add(sheet_name)

        return {
            "tenant_name": tenant_name,
            "tenant_id": str(tenant_id),
            "created_at": tenant_doc.get("created_at", datetime.utcnow()).isoformat(),
            "statistics": {
                "total_files": len(unique_files),
                "total_batches": len(unique_batches),
                "total_sheets": len(total_sheets),
                "total_records": len(raw_data),
                "total_data_sources": 0  # Placeholder - would need to query MongoDB separately
            }
        }