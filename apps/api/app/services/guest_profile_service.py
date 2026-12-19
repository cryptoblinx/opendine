"""
Guest CRM service.

Maintains per-restaurant guest profiles. Profiles are created on first
reservation and updated on each relevant status transition.
All public functions are wrapped in try/except at the call site so they
never block business-critical reservation flows.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from sqlalchemy.orm import Session

from app.models.guest_profile import GuestProfile

if TYPE_CHECKING:
    from app.models.reservation import Reservation

logger = logging.getLogger(__name__)


def get_or_create_profile(
    db: Session,
    *,
    restaurant_id: str,
    user_id: str,
) -> GuestProfile:
    """Return the existing profile or insert a blank one (flush, no commit)."""
    profile = (
        db.query(GuestProfile)
        .filter(
            GuestProfile.restaurant_id == restaurant_id,
            GuestProfile.user_id == user_id,
        )
        .first()
    )
    if profile is None:
        profile = GuestProfile(restaurant_id=restaurant_id, user_id=user_id)
        db.add(profile)
        db.flush()
    return profile


def record_reservation_created(db: Session, reservation: "Reservation") -> None:
    """Increment total_reservations when a new reservation is persisted."""
    try:
        profile = get_or_create_profile(
            db, restaurant_id=reservation.restaurant_id, user_id=reservation.user_id
        )
        profile.total_reservations += 1
        db.commit()
    except Exception:
        logger.exception(
            "GuestProfile update failed on reservation_created reservation_id=%s",
            reservation.id,
        )


def record_status_change(
    db: Session, reservation: "Reservation", new_status: str
) -> None:
    """Update profile counters and visit dates on reservation status transitions."""
    try:
        profile = get_or_create_profile(
            db, restaurant_id=reservation.restaurant_id, user_id=reservation.user_id
        )
        visit_date = reservation.reservation_date

        if new_status == "completed":
            profile.completed_visits += 1
            profile.total_covers += reservation.party_size
            if profile.last_visit_date is None or visit_date > profile.last_visit_date:
                profile.last_visit_date = visit_date
            if (
                profile.first_visit_date is None
                or visit_date < profile.first_visit_date
            ):
                profile.first_visit_date = visit_date
        elif new_status == "no_show":
            profile.no_show_count += 1
        elif new_status == "cancelled":
            profile.cancelled_count += 1

        db.commit()
    except Exception:
        logger.exception(
            "GuestProfile update failed on status_change reservation_id=%s new_status=%s",
            reservation.id,
            new_status,
        )


def get_profiles_for_restaurant(
    db: Session,
    restaurant_id: str,
    *,
    vip_only: bool = False,
    search: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[GuestProfile], int]:
    from sqlalchemy import or_
    from app.models.user import User

    q = (
        db.query(GuestProfile)
        .join(User, GuestProfile.user_id == User.id)
        .filter(GuestProfile.restaurant_id == restaurant_id)
    )

    if vip_only:
        q = q.filter(GuestProfile.is_vip.is_(True))

    if search:
        term = f"%{search}%"
        q = q.filter(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.contact_email.ilike(term),  # web guests' typed email
                User.phone.ilike(term),
            )
        )

    total = q.count()
    items = (
        q.order_by(
            GuestProfile.completed_visits.desc(),
            GuestProfile.last_visit_date.desc(),
        )
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def update_profile(
    db: Session,
    profile_id: str,
    *,
    is_vip: bool | None = None,
    tags: list[str] | None = None,
    internal_notes: str | None = None,
) -> GuestProfile | None:
    profile = db.get(GuestProfile, profile_id)
    if not profile:
        return None
    if is_vip is not None:
        profile.is_vip = is_vip
    if tags is not None:
        profile.set_tags(tags)
    if internal_notes is not None:
        profile.internal_notes = internal_notes
    db.commit()
    db.refresh(profile)
    return profile
