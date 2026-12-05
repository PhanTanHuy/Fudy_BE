from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.database.session import get_db
from app.models.catalog import Restaurant
from app.models.delivery import DriverProfile
from app.models.enums import (
    DriverApprovalStatus,
    RestaurantStatus,
    RoleName,
    UserStatus,
)
from app.models.finance import AdminLog
from app.models.identity import Role, User
from app.schemas.admin import (
    AdminCustomerPage,
    AdminCustomerRead,
    AdminDashboardSummary,
    AdminDriverPage,
    AdminDriverRead,
    AdminRestaurantPage,
    AdminRestaurantRead,
    CustomerStatusUpdate,
    DriverStatusUpdate,
    RestaurantStatusUpdate,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _count_customers(db: Session, status_filter: UserStatus | None = None) -> int:
    query = select(func.count(User.id)).join(User.roles).where(Role.name == RoleName.CUSTOMER)
    if status_filter is not None:
        query = query.where(User.status == status_filter)
    return db.scalar(query) or 0


def _record_admin_action(
    db: Session,
    admin: User,
    *,
    action: str,
    entity_type: str,
    entity_id: UUID,
    description: str,
) -> None:
    db.add(
        AdminLog(
            admin_id=admin.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            description=description,
        )
    )


@router.get("/dashboard", response_model=AdminDashboardSummary)
def get_dashboard_summary(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminDashboardSummary:
    return AdminDashboardSummary(
        customers_total=_count_customers(db),
        customers_active=_count_customers(db, UserStatus.ACTIVE),
        restaurants_total=db.scalar(select(func.count(Restaurant.id))) or 0,
        restaurants_pending=db.scalar(
            select(func.count(Restaurant.id)).where(Restaurant.status == RestaurantStatus.PENDING)
        )
        or 0,
        drivers_total=db.scalar(select(func.count(DriverProfile.id))) or 0,
        drivers_pending=db.scalar(
            select(func.count(DriverProfile.id)).where(
                DriverProfile.approval_status == DriverApprovalStatus.PENDING
            )
        )
        or 0,
    )


@router.get("/customers", response_model=AdminCustomerPage)
def list_customers(
    search: str | None = Query(default=None, max_length=150),
    status_filter: UserStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminCustomerPage:
    query = select(User).join(User.roles).where(Role.name == RoleName.CUSTOMER)
    if status_filter is not None:
        query = query.where(User.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(User.full_name.ilike(pattern), User.phone.ilike(pattern)))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = db.scalars(
        query.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return AdminCustomerPage(
        items=[AdminCustomerRead.model_validate(user) for user in users],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.patch(
    "/customers/{user_id}/status",
    response_model=AdminCustomerRead,
)
def update_customer_status(
    user_id: UUID,
    payload: CustomerStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminCustomerRead:
    customer = db.scalar(
        select(User).join(User.roles).where(User.id == user_id, Role.name == RoleName.CUSTOMER)
    )
    if customer is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy khách hàng.")
    if customer.id == admin.id and payload.status == UserStatus.BLOCKED:
        raise HTTPException(status_code=409, detail="Bạn không thể tự khóa tài khoản quản trị.")
    if customer.status != payload.status:
        old_status = customer.status.value
        customer.status = payload.status
        _record_admin_action(
            db,
            admin,
            action="customer.status_updated",
            entity_type="customer",
            entity_id=customer.id,
            description=f"{old_status} -> {payload.status.value}",
        )
        db.commit()
        db.refresh(customer)
    return AdminCustomerRead.model_validate(customer)


@router.get("/restaurants", response_model=AdminRestaurantPage)
def list_restaurants(
    search: str | None = Query(default=None, max_length=150),
    status_filter: RestaurantStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminRestaurantPage:
    query = select(Restaurant, User.full_name, User.phone).join(User, Restaurant.owner_id == User.id)
    if status_filter is not None:
        query = query.where(Restaurant.status == status_filter)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            or_(
                Restaurant.name.ilike(pattern),
                Restaurant.address.ilike(pattern),
                User.full_name.ilike(pattern),
                User.phone.ilike(pattern),
            )
        )

    count_query = select(func.count()).select_from(query.subquery())
    total = db.scalar(count_query) or 0
    rows = db.execute(
        query.order_by(Restaurant.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AdminRestaurantRead(
            id=restaurant.id,
            name=restaurant.name,
            address=restaurant.address,
            status=restaurant.status,
            is_open=restaurant.is_open,
            created_at=restaurant.created_at,
            owner_name=owner_name,
            owner_phone=owner_phone,
        )
        for restaurant, owner_name, owner_phone in rows
    ]
    return AdminRestaurantPage(items=items, page=page, page_size=page_size, total=total)


@router.patch("/restaurants/{restaurant_id}/status", response_model=AdminRestaurantRead)
def update_restaurant_status(
    restaurant_id: UUID,
    payload: RestaurantStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminRestaurantRead:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy nhà hàng.")
    old_status = restaurant.status
    if old_status != payload.status:
        restaurant.status = payload.status
        _record_admin_action(
            db,
            admin,
            action="restaurant.status_updated",
            entity_type="restaurant",
            entity_id=restaurant.id,
            description=f"{old_status.value} -> {payload.status.value}",
        )
        db.commit()
        db.refresh(restaurant)
    owner = db.get(User, restaurant.owner_id)
    if owner is None:
        raise HTTPException(status_code=409, detail="Nhà hàng không có tài khoản chủ sở hữu hợp lệ.")
    return AdminRestaurantRead(
        id=restaurant.id,
        name=restaurant.name,
        address=restaurant.address,
        status=restaurant.status,
        is_open=restaurant.is_open,
        created_at=restaurant.created_at,
        owner_name=owner.full_name,
        owner_phone=owner.phone,
    )


@router.get("/drivers", response_model=AdminDriverPage)
def list_drivers(
    search: str | None = Query(default=None, max_length=150),
    approval_status: DriverApprovalStatus | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> AdminDriverPage:
    query = select(DriverProfile, User).join(User, DriverProfile.user_id == User.id)
    if approval_status is not None:
        query = query.where(DriverProfile.approval_status == approval_status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.full_name.ilike(pattern),
                User.phone.ilike(pattern),
                DriverProfile.license_plate.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.execute(
        query.order_by(DriverProfile.approval_status, User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        AdminDriverRead(
            id=driver.id,
            user_id=user.id,
            full_name=user.full_name,
            phone=user.phone,
            user_status=user.status,
            approval_status=driver.approval_status,
            vehicle_type=driver.vehicle_type,
            license_plate=driver.license_plate,
            is_online=driver.is_online,
        )
        for driver, user in rows
    ]
    return AdminDriverPage(items=items, page=page, page_size=page_size, total=total)


@router.patch("/drivers/{driver_id}/status", response_model=AdminDriverRead)
def update_driver_status(
    driver_id: UUID,
    payload: DriverStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminDriverRead:
    driver = db.get(DriverProfile, driver_id)
    if driver is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài xế.")
    if driver.approval_status != payload.approval_status:
        old_status = driver.approval_status.value
        driver.approval_status = payload.approval_status
        _record_admin_action(
            db,
            admin,
            action="driver.approval_updated",
            entity_type="driver",
            entity_id=driver.id,
            description=f"{old_status} -> {payload.approval_status.value}",
        )
        db.commit()
        db.refresh(driver)
    user = db.get(User, driver.user_id)
    if user is None:
        raise HTTPException(status_code=409, detail="Tài xế không có tài khoản hợp lệ.")
    return AdminDriverRead(
        id=driver.id,
        user_id=user.id,
        full_name=user.full_name,
        phone=user.phone,
        user_status=user.status,
        approval_status=driver.approval_status,
        vehicle_type=driver.vehicle_type,
        license_plate=driver.license_plate,
        is_online=driver.is_online,
    )
