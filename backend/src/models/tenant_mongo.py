from datetime import datetime
from typing import Optional, Dict, Any, List

from pydantic import BaseModel, Field
from src.models.base import PyObjectId, BaseMongoModel


# TENANTS MODEL (MongoDB)
class TenantMongo(BaseMongoModel):
    tenant_id: int = Field(unique=True)
    tenant_name: str = Field(unique=True, max_length=255)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    is_active: bool = Field(default=True)
    
    class Config:
        populate_by_name = True


# Global Data Sources (constant for all tenants) in MongoDB
class DataSourceMongo(BaseMongoModel):
    source_name: str = Field(max_length=255, unique=True)
    source_type: str = Field(max_length=100)
    source_image_url: Optional[str] = Field(default=None, max_length=2048)
    description: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True


# Junction document for many-to-many relationship between tenants and data sources in MongoDB
class TenantDataSourceMongo(BaseMongoModel):
    tenant_id: int
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    
    # Additional configuration per tenant-datasource combination
    is_enabled: bool = Field(default=True)
    configuration: Optional[Dict[str, Any]] = Field(default=None)

    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True


# Service configuration document in MongoDB
class TenantDatasourceServiceMongo(BaseMongoModel):
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    tenant_id: int

    service_name: Optional[str] = Field(default=None, max_length=255)
    sheet_name: Optional[str] = Field(default=None, max_length=255)
    schema_data: Optional[Dict[str, Any]] = Field(default=None)
    description: Optional[str] = Field(default=None, max_length=500)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    
    # Reference to raw data in DuckDB
    raw_data_ids: List[str] = Field(default_factory=list)  # DuckDB raw_data.id references (UUID strings)

    class Config:
        populate_by_name = True