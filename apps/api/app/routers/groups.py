from datetime import date
import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.deps import CurrentUser, DbSession
from app.models.group import RestaurantGroup
from app.models.restaurant import Restaurant
from app.schemas.group import (
    GroupCreate,
    GroupRead,
    GroupUpdate,
    GroupAlternativesResponse,
)
from app.services.group_service import get_group_alternatives

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/groups", tags=["groups"])


# ─── Group CRUD ───────────────────────────────────────────────────────────────


@router.post("", response_model=GroupRead, status_code=status.HTTP_201_CREATED)
def create_group(payload: GroupCreate, current_user: CurrentUser, db: DbSession):
    existing = (
        db.query(RestaurantGroup).filter(RestaurantGroup.slug == payload.slug).first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Slug already in use")
    group = RestaurantGroup(
        owner_id=current_user.id,
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        logo_url=payload.logo_url,
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    return group


@router.get("/{group_id}", response_model=GroupRead)
def get_group(group_id: str, db: DbSession):
    group = db.get(RestaurantGroup, group_id)
    if not group or not group.is_active:
        raise HTTPException(status_code=404, detail="Group not found")
    return group


@router.patch("/{group_id}", response_model=GroupRead)
def update_group(
    group_id: str, payload: GroupUpdate, current_user: CurrentUser, db: DbSession
):
    group = db.get(RestaurantGroup, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.owner_id != current_user.id and current_user.role != "platform_admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(group, field, value)
    db.commit()
    db.refresh(group)
    return group


@router.get("/{group_id}/restaurants", response_model=list[dict])
def list_group_restaurants(group_id: str, db: DbSession):
    group = db.get(RestaurantGroup, group_id)
    if not group or not group.is_active:
        raise HTTPException(status_code=404, detail="Group not found")
    return [
        {"id": r.id, "name": r.name, "slug": r.slug, "city": r.city}
        for r in group.restaurants
        if r.is_active
    ]


# ─── Add / Remove restaurant from group ──────────────────────────────────────


@router.post("/{group_id}/restaurants/{restaurant_id}")
def add_restaurant_to_group(
    group_id: str,
    restaurant_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    group = db.get(RestaurantGroup, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.owner_id != current_user.id and current_user.role != "platform_admin":
        raise HTTPException(status_code=403, detail="Not authorized")

    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if restaurant.owner_id != current_user.id and current_user.role != "platform_admin":
        raise HTTPException(status_code=403, detail="Restaurant does not belong to you")

    restaurant.group_id = group_id
    db.commit()
    db.refresh(restaurant)
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "group_id": restaurant.group_id,
    }


@router.delete("/{group_id}/restaurants/{restaurant_id}")
def remove_restaurant_from_group(
    group_id: str,
    restaurant_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    group = db.get(RestaurantGroup, group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    if group.owner_id != current_user.id and current_user.role != "platform_admin":
        raise HTTPException(status_code=403, detail="Not authorized")

    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant or restaurant.group_id != group_id:
        raise HTTPException(status_code=404, detail="Restaurant not in this group")

    restaurant.group_id = None
    db.commit()
    db.refresh(restaurant)
    return {
        "id": restaurant.id,
        "name": restaurant.name,
        "group_id": restaurant.group_id,
    }


# ─── Alternatives endpoint ────────────────────────────────────────────────────


@router.get("/{group_id}/alternatives", response_model=GroupAlternativesResponse)
def group_alternatives(
    group_id: str,
    db: DbSession,
    req_date: date = Query(..., alias="date"),
    party_size: int = Query(..., ge=1, le=20),
):
    group = db.get(RestaurantGroup, group_id)
    if not group or not group.is_active:
        raise HTTPException(status_code=404, detail="Group not found")

    source = (
        db.query(Restaurant)
        .filter(
            Restaurant.group_id == group_id,
            Restaurant.is_active.is_(True),
            Restaurant.approval_status == "approved",
        )
        .first()
    )
    if not source:
        return GroupAlternativesResponse(
            group_id=group_id,
            group_name=group.name,
            alternatives=[],
        )

    alternatives = get_group_alternatives(
        db=db,
        source_restaurant=source,
        group_id=group_id,
        req_date=req_date,
        party_size=party_size,
    )
    return GroupAlternativesResponse(
        group_id=group_id,
        group_name=group.name,
        alternatives=alternatives,
    )
