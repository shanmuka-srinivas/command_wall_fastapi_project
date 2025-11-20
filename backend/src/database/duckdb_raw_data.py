import json
import uuid
import duckdb
import datetime
import os
from typing import Optional, Dict, Any, List
from contextlib import contextmanager

from fastapi import HTTPException


# DuckDB raw data management module
# DuckDB raw data management module for storing and retrieving raw data
class DuckDBRawDataManager:
    def __init__(self, db_path: str = None):
        # Get the path one level up (src/)
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        default_db_path = os.path.join(base_dir, "raw_data.duckdb")
        self.db_path = db_path or default_db_path
        self._initialize_database()
    
    def _initialize_database(self):
        """Initialize the DuckDB database with required tables"""
        with self.get_connection() as conn:
            # Create raw_data table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS raw_data (
                    data_id VARCHAR PRIMARY KEY,
                    tenant_id INTEGER,
                    tenant_datasource_service_id VARCHAR,
                    data_payload JSON,
                    raw_file_content VARCHAR, -- base64 encoded
                    extracted_data JSON,
                    data_hash VARCHAR,
                    processing_status VARCHAR DEFAULT 'pending',
                    created_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    processed_timestamp TIMESTAMP
                )
            """)
            
            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_tenant_id ON raw_data(tenant_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_service_id ON raw_data(tenant_datasource_service_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_data_hash ON raw_data(data_hash)")
    
    @contextmanager
    def get_connection(self):
        """Get a DuckDB connection"""
        conn = duckdb.connect(self.db_path)
        try:
            yield conn
        finally:
            conn.close()

    def insert_raw_data(
            self,
            data_id: Optional[str] = None,
            tenant_id: int = None,
            tenant_datasource_service_id: str = None,
            data_payload: Dict[str, Any] = None,
            raw_file_content: Optional[str] = None,
            extracted_data: Optional[Dict[str, Any]] = None,
            data_hash: Optional[str] = None,
            processing_status: str = "pending"
    ):
        """Insert or update raw data in DuckDB"""
        data_id = data_id or str(uuid.uuid4())
        with self.get_connection() as conn:
            # Check if record exists for the same tenant and service
            existing = conn.execute("""
                SELECT data_id, data_payload 
                FROM raw_data 
                WHERE tenant_id = ? AND tenant_datasource_service_id = ?
            """, [tenant_id, tenant_datasource_service_id]).fetchone()

            if existing:
                existing_data_id, existing_payload_json = existing
                try:
                    existing_payload = json.loads(existing_payload_json) if existing_payload_json else []
                except Exception:
                    existing_payload = []

                # Update the new data
                if isinstance(existing_payload, list) and isinstance(data_payload, list):
                    existing_extracted_data = conn.execute("""
                                                        SELECT extracted_data
                                                        FROM raw_data
                                                        WHERE tenant_id = ? AND tenant_datasource_service_id = ?
                                                    """, [tenant_id, tenant_datasource_service_id]).fetchone()[0]
                    if existing_extracted_data:
                        try:
                            existing_extracted_data = json.loads(existing_extracted_data)
                        except Exception:
                            existing_extracted_data = {}
                        if not isinstance(existing_extracted_data, dict):
                            existing_extracted_data = {}
                        existing_extracted_fields = existing_extracted_data["fields"]
                        if existing_extracted_fields:
                            for field in existing_extracted_fields:
                                for new_item in data_payload:
                                    for exist_item in existing_payload:
                                        for new_item_key in new_item.keys():
                                            if new_item_key == field or new_item_key not in exist_item:
                                                exist_item[new_item_key] = new_item[new_item_key]
                        else:
                            existing_payload = data_payload
                    else:
                        # If there is no extracted_data yet, replace the existing payload with the new one
                        existing_payload = data_payload

                conn.execute("""
                    UPDATE raw_data
                    SET data_payload = ?, 
                        processed_timestamp = CURRENT_TIMESTAMP,
                        processing_status = ?
                    WHERE data_id = ?
                """, [
                    json.dumps(existing_payload),
                    processing_status,
                    existing_data_id
                ])
                return True
            else:
                # Insert as new record if not found
                # Prepare JSON values for insert without double-encoding if already strings
                serialized_payload = json.dumps(data_payload) if not isinstance(data_payload, str) else data_payload
                serialized_extracted = None
                if extracted_data is not None:
                    serialized_extracted = json.dumps(extracted_data) if not isinstance(extracted_data, str) else extracted_data

                result = conn.execute("""
                    INSERT INTO raw_data (
                        data_id, tenant_id, tenant_datasource_service_id, data_payload,
                        raw_file_content, extracted_data, data_hash, processing_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    data_id, tenant_id, tenant_datasource_service_id,
                    serialized_payload, raw_file_content,
                    serialized_extracted,
                    data_hash, processing_status
                ])
                return True if result.rowcount > 0 else False
        return False
    
    def get_raw_data_by_service(self, service_id: str) -> List[Dict[str, Any]]:
        """Get all raw data for a specific service"""
        with self.get_connection() as conn:
            result = conn.execute("""
                SELECT * FROM raw_data 
                WHERE tenant_datasource_service_id = ?
                ORDER BY created_timestamp
            """, [str(service_id)])
            
            rows = result.fetchall()
            columns = [desc[0] for desc in result.description]
            
            # Convert to list of dictionaries
            data_items = []
            for row in rows:
                row_dict = dict(zip(columns, row))
                # Parse JSON fields
                if row_dict['data_payload']:
                    row_dict['data_payload'] = json.loads(row_dict['data_payload'])
                if row_dict['extracted_data']:
                    row_dict['extracted_data'] = json.loads(row_dict['extracted_data'])
                data_items.append(row_dict)
            
            return data_items
    
    def get_raw_data_by_tenant(self, tenant_id: int) -> List[Dict[str, Any]]:
        """Get all raw data for a specific tenant"""
        with self.get_connection() as conn:
            result = conn.execute("""
                SELECT * FROM raw_data 
                WHERE tenant_id = ?
                ORDER BY created_timestamp
            """, [tenant_id])
            
            rows = result.fetchall()
            columns = [desc[0] for desc in result.description]
            
            # Convert to list of dictionaries
            data_items = []
            for row in rows:
                row_dict = dict(zip(columns, row))
                # Parse JSON fields
                if row_dict['data_payload']:
                    row_dict['data_payload'] = json.loads(row_dict['data_payload'])
                if row_dict['extracted_data']:
                    row_dict['extracted_data'] = json.loads(row_dict['extracted_data'])
                data_items.append(row_dict)
            
            return data_items
    
    def migrate_from_mariadb(self, mariadb_session):
        """Migrate raw data from MariaDB to DuckDB"""
        from sqlalchemy import text
        
        # Fetch all raw data from MariaDB
        result = mariadb_session.execute(text("""
            SELECT data_id, tenant_id, tenant_datasource_service_id, 
                   data_payload, raw_file_content, extracted_data, 
                   data_hash, processing_status, created_timestamp, processed_timestamp
            FROM raw_data
        """))
        
        rows = result.fetchall()
        print(f"Migrating {len(rows)} raw data records from MariaDB to DuckDB...")
        
        for row in rows:
            # Convert bytes to base64 string for storage
            raw_content_str = None
            if row.raw_file_content:
                import base64
                raw_content_str = base64.b64encode(row.raw_file_content).decode('utf-8')
            
            # Insert into DuckDB
            self.insert_raw_data(
                data_id=str(row.data_id),
                tenant_id=row.tenant_id,
                tenant_datasource_service_id=row.tenant_datasource_service_id,
                data_payload=row.data_payload,
                raw_file_content=raw_content_str,
                extracted_data=row.extracted_data,
                data_hash=row.data_hash,
                processing_status=row.processing_status
            )
        
        print(f"Successfully migrated {len(rows)} records to DuckDB")
    
    def get_data_statistics(self) -> Dict[str, Any]:
        """Get statistics about the raw data"""
        with self.get_connection() as conn:
            # Total count
            total_count = conn.execute("SELECT COUNT(*) FROM raw_data").fetchone()[0]
            
            # Count by tenant
            tenant_counts = conn.execute("SELECT tenant_id, COUNT(*) as count FROM raw_data GROUP BY tenant_id").fetchall()
            
            # Count by service
            service_counts = conn.execute("SELECT tenant_datasource_service_id, COUNT(*) as count FROM raw_data GROUP BY tenant_datasource_service_id").fetchall()
            
            return {
                "total_records": total_count,
                "records_by_tenant": {str(t[0]): t[1] for t in tenant_counts},
                "records_by_service": {str(s[0]): s[1] for s in service_counts}
            }

    def delete_all_rows(self):
        """Delete all rows from the raw_data table (useful for testing)"""
        with self.get_connection() as conn:
            conn.execute("DELETE FROM raw_data")

    def upsert_extracted_data(
            self,
            tenant_datasource_service_id: str,
            fields: list[str],
            updated_time: Optional[str] = None
    ):
        """
        Insert or update only the extracted_data field for a given service.
        extracted_data format:
        {
        "fields": ["...", "..."],
        "updated_time": "2025-10-18T12:00:00"
        }
        """

        updated_time = updated_time or datetime.datetime.utcnow().isoformat()

        with self.get_connection() as conn:
            # Check if record exists for this service
            existing = conn.execute("""
                SELECT extracted_data
                FROM raw_data
                WHERE tenant_datasource_service_id = ?
            """, [tenant_datasource_service_id]).fetchone()

            if existing and existing[0] is not None:
                existing_extracted_json = existing[0]
                try:
                    existing_extracted_data = json.loads(existing_extracted_json) if existing_extracted_json else {}
                except Exception:
                    existing_extracted_data = {}

                # Ensure payload is a dict with expected keys
                if not isinstance(existing_extracted_data, dict):
                    existing_extracted_data = {}

                existing_fields = set(existing_extracted_data.get("fields", []))
                new_fields = set(fields)
                merged_fields = list(existing_fields.union(new_fields))

                # Update payload
                updated_payload = {
                    "fields": merged_fields,
                    "updated_time": updated_time
                }

                conn.execute("""
                    UPDATE raw_data
                    SET extracted_data = ?
                    WHERE tenant_datasource_service_id = ?
                    RETURNING 1
                """, [json.dumps(updated_payload), tenant_datasource_service_id]).fetchall()
                return True
            else:
                new_payload = {
                    "fields": fields,
                    "updated_time": updated_time
                }

                result = conn.execute("""
                    UPDATE raw_data
                    SET extracted_data = ?
                    WHERE tenant_datasource_service_id = ?
                    RETURNING 1
                """, [
                    json.dumps(new_payload),
                    tenant_datasource_service_id
                ]).fetchall()
                return True
        return False


    # def get_raw_data_by_data_id(self, data_id: str) -> List[Dict[str, Any]]:
    #     """Get all raw data for a specific data_id"""
    #     with self.get_connection() as conn:
    #         query = "SELECT * FROM raw_data WHERE data_id = ?"
    #         cursor = conn.execute(query, [data_id])
    #         result = cursor.fetchone()
    #
    #         if not result:
    #             conn.close()
    #             raise HTTPException(status_code=404, detail="Record not found")
    #
    #         # Extract column names
    #         columns = [desc[0] for desc in cursor.description]
    #         data = dict(zip(columns, result))
    #         conn.close()
    #
    #         # 🔹 Try parsing any string fields that look like JSON
    #         for key, value in data.items():
    #             if isinstance(value, str):
    #                 try:
    #                     data[key] = json.loads(value)
    #                 except (json.JSONDecodeError, TypeError):
    #                     # leave as is if not JSON
    #                     pass
    #
    #         return data

# Global instance
duckdb_raw_data_manager = DuckDBRawDataManager()