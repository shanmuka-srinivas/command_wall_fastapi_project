from typing import List, Optional

from pydantic import BaseModel, Field

from src.models.base import PyObjectId, BaseMongoModel
from datetime import datetime, timezone


# --- KPI Pack Models ---
# These models are designed based on the provided UI for KPI Packs.

class KPIPackCreate(BaseModel):
    """Model for creating a new KPI Pack."""
    name: str
    description: str
    image_url: str  # Ensures the URL is valid
    tags: List[str] = ()
    sector: Optional[str] = None  # Optional field for sector categorization
    category: Optional[str] = None  # Optional field for category
    # created_at and updated_at are set automatically in the DB/model, not required here



class KPIPackUpdate(BaseModel):
    """Model for updating an existing KPI Pack. All fields are optional."""
    name: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    tags: Optional[List[str]] = None
    sector: Optional[str] = None  # Optional field for sector categorization
    category: Optional[str] = None  # Optional field for category
    # updated_at is set automatically in the DB/model, not required here
    imported_kpis: Optional[List[str]] = None  # List of imported KPI IDs


class KPIPack(BaseMongoModel):
    """
    The full database model for a KPI Pack.
    This is also used as the response model in FastAPI endpoints.
    """
    name: str
    description: str
    image_url: str
    sector: Optional[str] = None  # Optional field for sector categorization
    category: Optional[str] = None  # Optional field for category
    tags: List[str] = ()
    imported_kpi_ids: List[PyObjectId] = ()
    kpi_ids: List[PyObjectId] = ()
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))