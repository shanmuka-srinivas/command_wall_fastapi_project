from datetime import datetime
from typing import Optional, Dict, Any
from uuid import UUID, uuid4
from sqlalchemy.dialects.mysql import VARCHAR

from sqlmodel import SQLModel, Field
from sqlalchemy import LargeBinary, Column, JSON


# Raw data model that stays in MariaDB
class RawData(SQLModel, table=True):
    __tablename__ = "raw_data"

    data_id: Optional[UUID] = Field(default_factory=uuid4, primary_key=True)
    tenant_id: int  # No foreign key since tenants are now in MongoDB
    # Using VARCHAR to store the string representation of PyObjectId
    tenant_datasource_service_id: str = Field(max_length=24)  # Store MongoDB _id as string

    data_payload: Dict[str, Any] = Field(sa_column=Column(JSON))
    raw_file_content: bytes = Field(sa_column=Column(LargeBinary), default=None)
    extracted_data: Optional[Dict[str, Any]] = Field(sa_column=Column(JSON), default=None)

    # Metadata about the data
    data_hash: Optional[str] = Field(default=None, max_length=64)  # For deduplication
    processing_status: Optional[str] = Field(default="pending", max_length=50)  # pending, processed, failed

    created_timestamp: Optional[datetime] = Field(default_factory=datetime.utcnow)
    processed_timestamp: Optional[datetime] = Field(default=None)