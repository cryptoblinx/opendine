"""
Guest CRM endpoints.

Requires restaurant staff, admin, or platform_admin.
Diners cannot access guest profiles.
"""

from fastapi import APIRouter, HTTPException, Query

from app.core.guest import is_web_guest
from app.deps import CurrentUser, DbSession, require_restaurant_access
from app.models.guest_profile import GuestProfile
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.guest_profile import (
    GuestProfileRead,
    GuestProfileUpdate,
    GuestProfileWithUser,
)
from app.services.guest_profile_service import (
    get_profiles_for_restaurant,
    update_profile,
)

router = APIRouter(prefix="/restaurants/{restaurant_id}/guests", tags=["guests"])


def _require_staff(
    restaurant_id: str, current_user: CurrentUser, db: DbSession
) -> None:
    if current_user.role == "diner":
        raise HTTPException(status_code=403, detail="Access denied")
    require_restaurant_access(restaurant_id, current_user, db)


def _enrich(profile: GuestProfile, db: DbSession) -> GuestProfileWithUser:
    base = GuestProfileRead.from_orm_with_tags(profile)
    user = db.get(User, profile.user_id)
    if user is None:
        email = ""
    elif is_web_guest(user):
        # The placeholder means nothing to staff: show what the guest typed.
        email = user.contact_email or ""
    else:
        email = user.email
    return GuestProfileWithUser(
        **base.model_dump(),
        full_name=user.full_name if user else "",
        email=email,
        phone=user.phone if user else None,
    )


@router.get("", response_model=PaginatedResponse[GuestProfileWithUser])
def list_guests(
    restaurant_id: str,
    vip_only: bool = Query(False),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    _require_staff(restaurant_id, current_user, db)
    profiles, total = get_profiles_for_restaurant(
        db,
        restaurant_id,
        vip_only=vip_only,
        search=search,
        skip=(page - 1) * size,
        limit=size,
    )
    items = [_enrich(p, db) for p in profiles]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.get("/{profile_id}", response_model=GuestProfileWithUser)
def get_guest(
    restaurant_id: str,
    profile_id: str,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    _require_staff(restaurant_id, current_user, db)
    profile = db.get(GuestProfile, profile_id)
    if not profile or profile.restaurant_id != restaurant_id:
        raise HTTPException(status_code=404, detail="Guest profile not found")
    return _enrich(profile, db)


@router.patch("/{profile_id}", response_model=GuestProfileRead)
def update_guest(
    restaurant_id: str,
    profile_id: str,
    payload: GuestProfileUpdate,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    _require_staff(restaurant_id, current_user, db)
    profile = db.get(GuestProfile, profile_id)
    if not profile or profile.restaurant_id != restaurant_id:
        raise HTTPException(status_code=404, detail="Guest profile not found")

    updates = payload.model_dump(exclude_unset=True)
    updated = update_profile(
        db,
        profile_id,
        is_vip=updates.get("is_vip"),
        tags=updates.get("tags"),
        internal_notes=updates.get("internal_notes"),
    )
    return GuestProfileRead.from_orm_with_tags(updated)
