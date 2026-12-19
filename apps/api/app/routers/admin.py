from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func
from app.models.restaurant import Restaurant
from app.models.user import User
from app.models.reservation import Reservation
from app.schemas.restaurant import RestaurantPrivateRead, RestaurantUpdate
from app.schemas.user import UserRead
from app.schemas.common import PaginatedResponse
from app.deps import CurrentUser, DbSession, require_role
from app.core.phone import is_reserved_email, to_e164
from app.core.security import hash_password

router = APIRouter(prefix="/admin", tags=["admin"])

admin_only = Depends(require_role("platform_admin"))


@router.get(
    "/restaurants",
    response_model=PaginatedResponse[RestaurantPrivateRead],
    dependencies=[admin_only],
)
def list_all_restaurants(
    db: DbSession,
    approval_status: str | None = None,
    city: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    q = db.query(Restaurant)
    if approval_status:
        q = q.filter(Restaurant.approval_status == approval_status)
    if city:
        q = q.filter(Restaurant.city.ilike(f"%{city}%"))
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return PaginatedResponse(
        items=items, total=total, page=page, size=size, pages=(total + size - 1) // size
    )


@router.patch(
    "/restaurants/{restaurant_id}",
    response_model=RestaurantPrivateRead,
    dependencies=[admin_only],
)
def admin_update_restaurant(
    restaurant_id: str, payload: RestaurantUpdate, db: DbSession
):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(r, field, value)
    db.commit()
    db.refresh(r)
    return r


@router.patch(
    "/restaurants/{restaurant_id}/approve",
    response_model=RestaurantPrivateRead,
    dependencies=[admin_only],
)
def approve_restaurant(restaurant_id: str, db: DbSession):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    r.approval_status = "approved"
    db.commit()
    db.refresh(r)
    return r


@router.patch(
    "/restaurants/{restaurant_id}/reject",
    response_model=RestaurantPrivateRead,
    dependencies=[admin_only],
)
def reject_restaurant(restaurant_id: str, db: DbSession):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    r.approval_status = "rejected"
    db.commit()
    db.refresh(r)
    return r


@router.patch(
    "/restaurants/{restaurant_id}/suspend",
    response_model=RestaurantPrivateRead,
    dependencies=[admin_only],
)
def suspend_restaurant(restaurant_id: str, db: DbSession):
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    r.approval_status = "suspended"
    db.commit()
    db.refresh(r)
    return r


@router.get(
    "/users", response_model=PaginatedResponse[UserRead], dependencies=[admin_only]
)
def list_users(
    db: DbSession,
    role: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    # restaurant_staff are managed at restaurant level, not from the platform admin
    q = db.query(User).filter(User.role != "restaurant_staff")
    if role:
        q = q.filter(User.role == role)
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return PaginatedResponse(
        items=items, total=total, page=page, size=size, pages=(total + size - 1) // size
    )


class CreateUserPayload(BaseModel):
    email: EmailStr
    full_name: str
    phone: str | None = None
    password: str = Field(..., min_length=8)
    role: str = "restaurant_admin"

    @field_validator("phone")
    @classmethod
    def normalise_phone(cls, v: str | None) -> str | None:
        return to_e164(v)


class RoleUpdate(BaseModel):
    role: str


_ALLOWED_ROLES = {"diner", "restaurant_admin", "platform_admin"}


@router.patch(
    "/users/{user_id}/role", response_model=UserRead, dependencies=[admin_only]
)
def update_user_role(
    user_id: str, payload: RoleUpdate, db: DbSession, current_user: CurrentUser
):
    if str(current_user.id) == user_id:
        raise HTTPException(status_code=400, detail="Cannot change your own role")
    if payload.role not in _ALLOWED_ROLES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid role. Must be one of: {', '.join(_ALLOWED_ROLES)}",
        )
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    u.role = payload.role
    db.commit()
    db.refresh(u)
    return u


@router.post("/users", response_model=UserRead, dependencies=[admin_only])
def admin_create_user(payload: CreateUserPayload, db: DbSession):
    if payload.role not in _ALLOWED_ROLES:
        raise HTTPException(status_code=422, detail="Invalid role")
    if is_reserved_email(payload.email):
        raise HTTPException(
            status_code=400, detail="This email cannot be used. Please use another one."
        )
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        phone=payload.phone,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/metrics", dependencies=[admin_only])
def platform_metrics(db: DbSession):
    # Seed data, tests and demos are retired by deactivating their users, not
    # by deleting rows. Counting every row reported the retired ones as the
    # platform, so everything here is scoped to live accounts: a restaurant
    # counts while its owner is active, and a booking while its restaurant does.
    live_restaurants = (
        db.query(Restaurant.id)
        .join(User, Restaurant.owner_id == User.id)
        .filter(User.is_active.is_(True))
    )
    live_reservations = db.query(Reservation.id).filter(
        Reservation.restaurant_id.in_(live_restaurants.subquery().select())
    )
    return {
        "total_restaurants": live_restaurants.count(),
        "approved_restaurants": live_restaurants.filter(
            Restaurant.approval_status == "approved"
        ).count(),
        "pending_restaurants": live_restaurants.filter(
            Restaurant.approval_status == "pending"
        ).count(),
        "total_users": db.query(func.count(User.id))
        .filter(User.is_active.is_(True))
        .scalar(),
        "total_reservations": live_reservations.count(),
        "confirmed_reservations": live_reservations.filter(
            Reservation.status == "confirmed"
        ).count(),
    }
