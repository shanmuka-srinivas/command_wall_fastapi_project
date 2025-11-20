from typing import Optional

from pydantic import BaseModel, Field, ConfigDict
from sqlmodel import Session

from src.api.routers.kpi_compute_router import quick_compute_kpi
from src.models.base import BaseMongoModel, PyObjectId
from src.models.user_auth import Role
from src.utils.utils import Status


class DataSourceConfig(BaseModel):
    source_kpi_id: Optional[PyObjectId] = None
    source_type: str
    source_name:str
    connection_details: dict
    units:str
    target_value: float
    threshold_value: float

class KPIWidget(BaseMongoModel):
    widget_name:str
    description: str
    position: int
    widget_type: str
    status: Status
    data_source: Optional[DataSourceConfig]= None
    metric_title: Optional[str] = None
    chart_title: Optional[str] = None
    chart_type: Optional[str] = None
    chart_height: Optional[float] = None
    map_title: Optional[str] = None
    map_height: Optional[float] = None
    display_style: Optional[str] = None
    drilldown_api: Optional[str] = None

class KPICard(BaseMongoModel):
    card_name: str
    description: str
    position: int
    maximum_widgets: int
    status: Status
    drilldown_enabled: bool
    linked_widgets: list[PyObjectId] = Field(default_factory=list)

class KPITemplate(BaseMongoModel):
    client_id: int
    name: str
    description: str
    layout_type: str
    roles: list[Role] = Field(default_factory=list)
    status: Status
    linked_cards: list[PyObjectId] = Field(default_factory=list)

class KPIWidgetCreate(BaseModel):
    widget_name:str
    description: str
    position: int
    widget_type: str
    status: Status
    data_source: Optional[DataSourceConfig]= None
    metric_title: Optional[str] = None
    chart_title: Optional[str] = None
    chart_type: Optional[str] = None
    chart_height: Optional[float] = None
    map_title: Optional[str] = None
    map_height: Optional[float] = None
    display_style: Optional[str] = None
    drilldown_api: Optional[str] = None

class KPIWidgetUpdate(BaseModel):
    widget_name: Optional[str] = None
    description: Optional[str] = None
    position: Optional[int] = None
    widget_type: Optional[str] = None
    status: Optional[Status] = None
    data_source: Optional[DataSourceConfig] = None
    metric_title: Optional[str] = None
    chart_title: Optional[str] = None
    chart_type: Optional[str] = None
    chart_height: Optional[float] = None
    map_title: Optional[str] = None
    map_height: Optional[float] = None
    display_style: Optional[str] = None
    drilldown_api: Optional[str] = None

class KPICardCreate(BaseModel):
    card_name: str
    description: str
    position: int
    maximum_widgets: int
    status: Status
    drilldown_enabled: bool

class KPICardUpdate(BaseModel):
    card_name: Optional[str] = None
    description: Optional[str] = None
    position: Optional[int] = None
    maximum_widgets: Optional[int] = None
    status: Optional[Status] = None
    drilldown_enabled: Optional[bool] = None


class KPITemplateCreate(BaseModel):
    name: str
    client_id: int
    description: str
    layout_type: str
    roles: list[Role]
    status: Status

class KPITemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    layout_type: Optional[str] = None
    roles: Optional[list[Role]] = []
    status: Optional[Status] = None