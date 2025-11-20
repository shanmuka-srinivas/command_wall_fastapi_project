from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, validator
from src.models.base import PyObjectId

# Schemas for API
class TenantCreate(BaseModel):
    tenant_id: int
    tenant_name: str
    is_active: bool = True


class TenantDatasourceServicesResponseData(BaseModel):
    services: List["TenantDatasourceServiceRead"]
    total_entries: int


class TenantUpdate(BaseModel):
    tenant_name: Optional[str] = None
    is_active: Optional[bool] = None


class TenantRead(BaseModel):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    tenant_id: int
    tenant_name: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_active: bool = True

    class Config:
        populate_by_name = True


class DataSourceCreate(BaseModel):
    source_name: str
    source_type: str
    source_image_url: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True


class DataSourceUpdate(BaseModel):
    source_name: Optional[str] = None
    source_type: Optional[str] = None
    source_image_url: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class DataSourceRead(BaseModel):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    source_name: str
    source_type: str
    source_image_url: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    is_tenant_connected: bool = False

    class Config:
        populate_by_name = True

    @validator("created_at", "updated_at", pre=True)
    def parse_mongo_date(cls, v):
        if isinstance(v, dict) and "$date" in v:
            number_long = v["$date"].get("$numberLong")
            if number_long:
                return datetime.fromtimestamp(int(number_long) / 1000)
        return v


class TenantDataSourceCreate(BaseModel):
    tenant_id: int
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    is_enabled: bool = True
    configuration: Optional[Dict[str, Any]] = None


class TenantDataSourceUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    configuration: Optional[Dict[str, Any]] = None


class TenantDataSourceRead(BaseModel):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    tenant_id: int
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    is_enabled: bool = True
    configuration: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        populate_by_name = True
    @validator("created_at", "updated_at", pre=True)
    def parse_mongo_date(cls, v):
        if isinstance(v, dict) and "$date" in v:
            number_long = v["$date"].get("$numberLong")
            if number_long:
                return datetime.fromtimestamp(int(number_long) / 1000)
        return v


class TenantDatasourceServiceCreate(BaseModel):
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    tenant_id: int
    service_name: Optional[str] = None
    sheet_name: Optional[str] = None
    schema_data: Optional[Dict[str, Any]] = None
    description: Optional[str] = None


class TenantDatasourceServiceUpdate(BaseModel):
    service_name: Optional[str] = None
    sheet_name: Optional[str] = None
    schema_data: Optional[Dict[str, Any]] = None
    description: Optional[str] = None


class TenantDatasourceServiceRead(BaseModel):
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    source_id: PyObjectId  # Reference to DataSourceMongo's _id
    tenant_id: int
    source_name: Optional[str] = None
    is_active: Optional[bool] = None
    service_name: Optional[str] = None
    sheet_name: Optional[str] = None
    schema_data: Optional[Dict[str, Any]] = None
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    raw_data_ids: List[str] = Field(default_factory=list)
    kpis_linked: Optional[int] = 0

    class Config:
        populate_by_name = True

    @validator("created_at", "updated_at", pre=True)
    def parse_mongo_date(cls, v):
        if isinstance(v, dict) and "$date" in v:
            number_long = v["$date"].get("$numberLong")
            if number_long:
                return datetime.fromtimestamp(int(number_long) / 1000)
        return v


class TenantSourceServices(BaseModel):
    source_id: PyObjectId
    source_name: str
    services: List[TenantDatasourceServiceRead]


class TenantDatasourceServicesBySourceResponse(BaseModel):
    sources: List[TenantSourceServices]  # Changed to a list of source-service mappings