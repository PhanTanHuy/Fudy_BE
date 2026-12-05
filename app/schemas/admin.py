from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import DriverApprovalStatus, RestaurantStatus, UserStatus


class AdminDashboardSummary(BaseModel):
    customers_total: int
    customers_active: int
    restaurants_total: int
    restaurants_pending: int
    drivers_total: int
    drivers_pending: int


class AdminCustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    phone: str
    avatar_url: str | None
    status: UserStatus
    created_at: datetime


class AdminRestaurantRead(BaseModel):
    id: UUID
    name: str
    address: str
    status: RestaurantStatus
    is_open: bool
    created_at: datetime
    owner_name: str
    owner_phone: str


class AdminDriverRead(BaseModel):
    id: UUID
    user_id: UUID
    full_name: str
    phone: str
    user_status: UserStatus
    approval_status: DriverApprovalStatus
    vehicle_type: str
    license_plate: str
    is_online: bool


class AdminCustomerPage(BaseModel):
    items: list[AdminCustomerRead]
    page: int
    page_size: int
    total: int


class AdminRestaurantPage(BaseModel):
    items: list[AdminRestaurantRead]
    page: int
    page_size: int
    total: int


class AdminDriverPage(BaseModel):
    items: list[AdminDriverRead]
    page: int
    page_size: int
    total: int


class CustomerStatusUpdate(BaseModel):
    status: UserStatus


class RestaurantStatusUpdate(BaseModel):
    status: RestaurantStatus


class DriverStatusUpdate(BaseModel):
    approval_status: DriverApprovalStatus
