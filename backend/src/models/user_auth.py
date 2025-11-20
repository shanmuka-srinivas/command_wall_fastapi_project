from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from typing import List, Union, Dict, Any
from datetime import datetime
from pydantic import BaseModel

class DepartmentDetails(BaseModel):
    id: int
    name: str

class User(BaseModel):
    id: int
    name: str
    email: str

class AuthUser(BaseModel):
    id: int
    name: str
    email: str
    date_of_acceptance: datetime
    role_id: int
    role_name: str
    departments: List[DepartmentDetails]
    department_units: List[DepartmentDetails]

class Subscription(BaseModel):
    tenant_id: int
    company_name: str
    contract_id: int
    contract_status: str
    contract_created_at: str  # Keep str if API returns raw string, else datetime
    plan_name: str
    plan_description: str
    subdomain: str


class Product(BaseModel):
    pricing_id: int
    product_id: int
    product_name: str
    product_description: str
    no_of_license: int
    start_date: str  # Can be converted to date if needed
    end_date: str
    unit_price: str
    pricing_status: str
    metadata: Union[List[Any], Dict[str, Any]]  # handles [] or {}
    is_active: bool


class AuthData(BaseModel):
    user: User
    session_id: str
    domain: str
    timestamp: datetime
    subscription: Subscription
    products: List[Product]


class AuthResponse(BaseModel):
    status: str
    authenticated: bool
    data: AuthData



from typing import List, Optional
from pydantic import BaseModel

class TenantRole(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    guard_name: Optional[str] = None


class Role(BaseModel):
    id: int
    name: str
    guard_name: str
    users: List[User]
    user_count: int
    permissions_count: int


class RolesData(BaseModel):
    tenant_id: int
    tenant_name: str
    database_name: str
    roles: List[Role]
    total_roles: int
    total_users: int


class RolesWithUsersResponse(BaseModel):
    status: str
    message: str
    data: RolesData
