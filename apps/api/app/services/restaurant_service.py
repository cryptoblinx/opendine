"""Restaurant CRUD and stats service."""

import re
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.restaurant import Restaurant, RestaurantHours, RestaurantStaff
from app.models.reservation import Reservation


# ─── Slug helpers ─────────────────────────────────────────────────────────────


def slugify(name: str) -> str:
    """Convert a restaurant name into a URL-safe slug."""
    slug = name.lower().strip()
    for pattern, replacement in [
        (r"[àáâãäåæ]", "a"),
        (r"[èéêë]", "e"),
        (r"[ìíîï]", "i"),
        (r"[òóôõöø]", "o"),
        (r"[ùúûü]", "u"),
        (r"[ñ]", "n"),
    ]:
        slug = re.sub(pattern, replacement, slug)
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def make_unique_slug(db: Session, name: str, exclude_id: str | None = None) -> str:
    """Generate a slug from a name that is unique in the DB."""
    base = slugify(name)
    slug = base
    counter = 1
    while True:
        q = db.query(Restaurant).filter(Restaurant.slug == slug)
        if exclude_id:
            q = q.filter(Restaurant.id != exclude_id)
        if not q.first():
            return slug
        slug = f"{base}-{counter}"
        counter += 1


# ─── Queries ──────────────────────────────────────────────────────────────────


def get_restaurants(
    db: Session,
    *,
    city: str | None = None,
    cuisine_type: str | None = None,
    price_range: int | None = None,
    search: str | None = None,
    approval_status: str = "approved",
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Restaurant], int]:
    """
    Return a paginated (items, total) tuple of restaurants.
    Filters are all optional and combinable.
    """
    q = db.query(Restaurant).filter(Restaurant.is_active.is_(True))

    if approval_status:
        q = q.filter(Restaurant.approval_status == approval_status)
    if city:
        q = q.filter(func.lower(Restaurant.city) == city.lower())
    if cuisine_type:
        q = q.filter(Restaurant.cuisine_type == cuisine_type)
    if price_range:
        q = q.filter(Restaurant.price_range == price_range)
    if search:
        pattern = f"%{search.lower()}%"
        q = q.filter(
            func.lower(Restaurant.name).like(pattern)
            | func.lower(Restaurant.description).like(pattern)
        )

    total = q.count()
    items = q.order_by(Restaurant.name).offset(skip).limit(limit).all()
    return items, total


def get_restaurant_by_id(db: Session, restaurant_id: str) -> Restaurant:
    """Return a restaurant or raise 404."""
    r = db.get(Restaurant, restaurant_id)
    if not r or not r.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    return r


def get_restaurant_by_slug(db: Session, slug: str) -> Restaurant:
    """Return a restaurant by slug or raise 404."""
    r = (
        db.query(Restaurant)
        .filter(Restaurant.slug == slug, Restaurant.is_active.is_(True))
        .first()
    )
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    return r


def get_restaurants_by_owner(
    db: Session, owner_id: str, restaurant_type: str | None = None
) -> list[Restaurant]:
    """Return the restaurants owned by a user, optionally of one product only.

    Callers that belong to a single product must pass `restaurant_type`.
    Without it this returns every restaurant the owner has, and a takeaway screen
    taking `[0]` of that list will happily render a reservations restaurant —
    which is exactly how the takeaway dashboard came to show a bar that does not
    exist, with every typed endpoint beneath it returning 404.
    """
    query = db.query(Restaurant).filter(
        Restaurant.owner_id == owner_id, Restaurant.is_active.is_(True)
    )
    if restaurant_type is not None:
        query = query.filter(Restaurant.restaurant_type == restaurant_type)
    return query.order_by(Restaurant.name).all()


def get_restaurants_managed_by(
    db: Session, user_id: str, restaurant_type: str | None = None
) -> list[Restaurant]:
    """Active restaurants the user runs as an active manager, without owning them."""
    query = (
        db.query(Restaurant)
        .join(RestaurantStaff, RestaurantStaff.restaurant_id == Restaurant.id)
        .filter(
            RestaurantStaff.user_id == user_id,
            RestaurantStaff.is_active.is_(True),
            RestaurantStaff.role == "manager",
            Restaurant.owner_id != user_id,
            Restaurant.is_active.is_(True),
        )
    )
    if restaurant_type is not None:
        query = query.filter(Restaurant.restaurant_type == restaurant_type)
    return query.order_by(Restaurant.name).all()


# ─── Mutations ────────────────────────────────────────────────────────────────


def create_restaurant(db: Session, data: dict[str, Any], owner_id: str) -> Restaurant:
    """Create a restaurant, auto-generating a unique slug from the name."""
    hours_data: list[dict] = data.pop("hours", [])
    # Auto-generate slug from name if not provided
    data["slug"] = make_unique_slug(db, data["name"])
    if not data.get("country"):
        data.pop("country", None)  # the instance default applies
    restaurant = Restaurant(**data, owner_id=owner_id, approval_status="approved")

    db.add(restaurant)
    db.flush()  # get the id before inserting hours

    for h in hours_data:
        db.add(RestaurantHours(restaurant_id=restaurant.id, **h))

    db.commit()
    db.refresh(restaurant)
    return restaurant


def update_restaurant(
    db: Session, restaurant_id: str, data: dict[str, Any]
) -> Restaurant:
    """Partial update of a restaurant. Regenerates slug if name changed."""
    r = get_restaurant_by_id(db, restaurant_id)
    if "name" in data and data["name"] and data["name"] != r.name:
        r.slug = make_unique_slug(db, data["name"], exclude_id=restaurant_id)
    for key, value in data.items():
        if key != "slug" and hasattr(r, key) and value is not None:
            setattr(r, key, value)
    r.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(r)
    return r


def approve_restaurant(db: Session, restaurant_id: str) -> Restaurant:
    """Mark a restaurant as approved (platform admin action)."""
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    r.approval_status = "approved"
    r.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(r)
    return r


def reject_restaurant(db: Session, restaurant_id: str, reason: str = "") -> Restaurant:
    """Mark a restaurant as rejected (platform admin action)."""
    r = db.get(Restaurant, restaurant_id)
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found"
        )
    r.approval_status = "rejected"
    r.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(r)
    return r


# ─── Stats ────────────────────────────────────────────────────────────────────


def get_restaurant_stats(db: Session, restaurant_id: str) -> dict[str, Any]:
    """
    Return reservation KPIs for a restaurant.
    Used by the dashboard panel.
    """
    from app.core.timezone import default_today

    today = default_today()

    base = db.query(Reservation).filter(
        Reservation.restaurant_id == restaurant_id,
        Reservation.status.notin_(["cancelled"]),
    )

    total = base.count()

    today_all = base.filter(Reservation.reservation_date == today)
    today_count = today_all.count()
    today_confirmed = today_all.filter(Reservation.status == "confirmed").count()
    today_guests = (
        db.query(func.sum(Reservation.party_size))
        .filter(
            Reservation.restaurant_id == restaurant_id,
            Reservation.reservation_date == today,
            Reservation.status.in_(["confirmed", "completed"]),
        )
        .scalar()
        or 0
    )

    no_show_today = today_all.filter(Reservation.status == "no_show").count()

    return {
        "total_reservations": total,
        "today_total": today_count,
        "today_confirmed": today_confirmed,
        "today_guests": today_guests,
        "today_no_show": no_show_today,
    }
