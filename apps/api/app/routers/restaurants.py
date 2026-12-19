import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session  # noqa: F401

from app.models.restaurant import RestaurantHours
from app.models.whatsapp import WhatsAppNumber
from app.schemas.restaurant import (
    RestaurantCreate,
    RestaurantPrivateRead,
    RestaurantPublicRead,
    RestaurantRead,
    RestaurantSettingsRead,
    RestaurantSettingsUpdate,
    RestaurantUpdate,
    RestaurantListRead,
    RestaurantHoursCreate,
    RestaurantHoursRead,
)
from app.schemas.common import PaginatedResponse
from app.deps import (
    CurrentUser,
    DbSession,
    require_operable_restaurant,
    require_restaurant_access,
)
from app.services import restaurant_service as svc

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/restaurants", tags=["restaurants"])


# ─── Public / discover ────────────────────────────────────────────────────────


@router.get("", response_model=PaginatedResponse[RestaurantListRead])
def list_restaurants(
    city: str | None = None,
    cuisine_type: str | None = None,
    price_range: int | None = None,
    search: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: DbSession = None,
):
    items, total = svc.get_restaurants(
        db,
        city=city,
        cuisine_type=cuisine_type,
        price_range=price_range,
        search=search,
        skip=(page - 1) * size,
        limit=size,
    )
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.get("/me", response_model=list[RestaurantPrivateRead | RestaurantRead])
def my_restaurants(
    current_user: CurrentUser,
    db: DbSession,
    restaurant_type: Literal["takeaway", "reservations"] | None = Query(
        default=None,
        description="Limit to one product. Omitted returns every restaurant owned or managed.",
    ),
):
    """Restaurants the caller owns, then those they manage, optionally of one product.

    Every panel page finds its restaurant here, so a manager used to get an
    empty panel. Owned restaurants come as RestaurantPrivateRead, with the tax id;
    managed ones as RestaurantRead, without it (managers never see the tax id).

    The type is a Literal rather than a free string on purpose. Callers use an
    empty result to decide the owner does not have that product — the takeaway
    dashboard redirects on it — so a typo'd value silently returning nothing
    would eject legitimate owners from their own dashboard. A wrong value has
    to fail loudly as a 422 instead.
    """
    owned = svc.get_restaurants_by_owner(
        db, current_user.id, restaurant_type=restaurant_type
    )
    managed = svc.get_restaurants_managed_by(
        db, current_user.id, restaurant_type=restaurant_type
    )
    return [RestaurantPrivateRead.model_validate(r) for r in owned] + [
        RestaurantRead.model_validate(r) for r in managed
    ]


# ── Must come before /{restaurant_id} to avoid slug matching as UUID ──────────


# The two reads below need no login, so they return RestaurantPublicRead: the
# restaurant as diners see it, without its owner or tax id.
# Managers get RestaurantRead from the update below and from /me; only /me for
# the restaurants a user owns, the create response and the admin endpoints
# return RestaurantPrivateRead.
@router.get("/slug/{slug}", response_model=RestaurantPublicRead)
def get_restaurant_by_slug(slug: str, db: DbSession):
    return svc.get_restaurant_by_slug(db, slug)


# ─── Authenticated restaurant management ─────────────────────────────────────


@router.get("/{restaurant_id}", response_model=RestaurantPublicRead)
def get_restaurant(restaurant_id: str, db: DbSession):
    return svc.get_restaurant_by_id(db, restaurant_id)


@router.post(
    "", response_model=RestaurantPrivateRead, status_code=status.HTTP_201_CREATED
)
def create_restaurant(
    payload: RestaurantCreate, current_user: CurrentUser, db: DbSession
):
    if current_user.role not in ("restaurant_admin", "platform_admin"):
        raise HTTPException(
            status_code=403, detail="Only restaurant admins can create restaurants"
        )
    data = payload.model_dump()
    restaurant = svc.create_restaurant(db, data, owner_id=current_user.id)
    return restaurant


# Only the owner, platform admins and active managers may change the
# restaurant — here, in its settings or in its hours. A
# manager can call this, so it returns RestaurantRead, without the tax id,
# which is the owner's: they read it from /me.
@router.patch("/{restaurant_id}", response_model=RestaurantRead)
def update_restaurant(
    restaurant_id: str,
    payload: RestaurantUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    restaurant = require_operable_restaurant(
        restaurant_id, current_user, db, management=True
    )
    # The tax id is the owner's: a manager never sees it (for a sole trader it
    # can be a personal id number), so must not overwrite it blind. A blank one never gets
    # here: RestaurantUpdate drops a null tax id before the route runs.
    is_owner = (
        current_user.role == "platform_admin" or restaurant.owner_id == current_user.id
    )
    if "tax_id" in payload.model_fields_set and not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the owner can change the tax id",
        )
    data = payload.model_dump(exclude_unset=True)
    return svc.update_restaurant(db, restaurant_id, data)


# ─── Operational settings ─────────────────────────────────────────────────────


def _read_settings(restaurant_id: str, db: Session) -> RestaurantSettingsRead:
    """Build the settings payload for a restaurant.

    Only an *active* whatsapp_numbers row counts as provisioned: the inbound
    webhook routes on `is_active`, so reporting an inactive number would tell
    the owner they are reachable when the routing gate would drop the message.
    """
    restaurant = svc.get_restaurant_by_id(db, restaurant_id)
    wa_number = (
        db.query(WhatsAppNumber)
        .filter(
            WhatsAppNumber.restaurant_id == restaurant_id,
            WhatsAppNumber.is_active.is_(True),
        )
        .first()
    )
    return RestaurantSettingsRead(
        whatsapp_enabled=restaurant.whatsapp_enabled,
        whatsapp_number=wa_number.phone_number if wa_number else None,
    )


@router.get("/{restaurant_id}/settings", response_model=RestaurantSettingsRead)
def get_restaurant_settings(
    restaurant_id: str, current_user: CurrentUser, db: DbSession
):
    require_restaurant_access(restaurant_id, current_user, db)
    return _read_settings(restaurant_id, db)


@router.post("/{restaurant_id}/settings", response_model=RestaurantSettingsRead)
def update_restaurant_settings(
    restaurant_id: str,
    payload: RestaurantSettingsUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_operable_restaurant(restaurant_id, current_user, db, management=True)
    svc.update_restaurant(db, restaurant_id, payload.model_dump(exclude_unset=True))
    return _read_settings(restaurant_id, db)


# ─── Hours ────────────────────────────────────────────────────────────────────


@router.put("/{restaurant_id}/hours", response_model=list[RestaurantHoursRead])
def set_hours(
    restaurant_id: str,
    hours: list[RestaurantHoursCreate],
    current_user: CurrentUser,
    db: DbSession,
):
    require_operable_restaurant(restaurant_id, current_user, db, management=True)
    # Replace all hours for this restaurant atomically
    db.query(RestaurantHours).filter(
        RestaurantHours.restaurant_id == restaurant_id
    ).delete()
    new_hours = [
        RestaurantHours(restaurant_id=restaurant_id, **h.model_dump()) for h in hours
    ]
    db.add_all(new_hours)
    db.commit()
    return new_hours
