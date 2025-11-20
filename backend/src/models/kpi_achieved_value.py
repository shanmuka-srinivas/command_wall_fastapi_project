from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from src.models.base import BaseMongoModel


class KPIAchievedValue(BaseMongoModel):
    date: Optional[str] = None
    kpi_name: Optional[str] = None
    logged_value: Optional[float] = None
    unit: Optional[str] = None
    frequency: Optional[str] = None
    kpi_threshold: Optional[str] = None
    client: Optional[int] = None
    logged_at: Optional[datetime] = None
    visited: Optional[list] = Field(default_factory=list)

class KPIAchievedValueCreate(BaseModel):
    kpi_threshold: str
    client_id: int