"""Booking without an account, and the private link that cancels it."""

from __future__ import annotations

import logging
import uuid

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.guest import WEB_GUEST_PASSWORD, is_web_guest
from app.core.phone import GUEST_EMAIL_DOMAIN
from app.core.security import read_guest_reservation_token
from app.core.timezone import restaurant_now, restaurant_tz
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.guest_reservation import (
    GuestReservationCreate,
    GuestReservationCreated,
    GuestReservationView,
)
from app.services.availability import slot_has_started, time_to_minutes
from app.services.reservation import cancel_reservation, check_booking, save_reservation

logger = logging.getLogger(__name__)

GUEST_SOURCE = "web"
# Bookings one phone or one email may hold at one restaurant on one day.
GUEST_BOOKINGS_PER_DAY = 3

_CAP_MESSAGE = "There are already several bookings with these details for that day. Please call the restaurant."
_BAD_LINK = "Invalid or expired link"
_CANNOT_CANCEL = "This booking can no longer be cancelled. Please call the restaurant."
_CANCELLABLE = ("pending", "confirmed")


def _guest_bookings_that_day(db: Session, payload: GuestReservationCreate) -> int:
    same_person = User.phone == payload.guest_phone
    if payload.guest_email:
        same_person = same_person | (
            func.lower(User.contact_email) == payload.guest_email.lower()
        )
    return (
        db.query(func.count(Reservation.id))
        .join(User, User.id == Reservation.user_id)
        .filter(
            Reservation.restaurant_id == payload.restaurant_id,
            Reservation.reservation_date == payload.reservation_date,
            Reservation.status != "cancelled",
            User.hashed_password == WEB_GUEST_PASSWORD,
            same_person,
        )
        .scalar()
        or 0
    )


def create_guest_reservation(
    db: Session, payload: GuestReservationCreate
) -> GuestReservationCreated:
    """Book a table for someone without an account.

    Every booking rule runs first (check_booking writes nothing), so a refused
    booking leaves no guest row behind.
    """
    slot = check_booking(db, payload, GUEST_SOURCE)

    if _guest_bookings_that_day(db, payload) >= GUEST_BOOKINGS_PER_DAY:
        logger.info(
            "Guest booking refused reason=daily_cap restaurant_id=%s date=%s",
            payload.restaurant_id,
            payload.reservation_date,
        )
        raise HTTPException(status_code=429, detail=_CAP_MESSAGE)

    guest = User(
        id=str(uuid.uuid4()),
        email=f"{uuid.uuid4().hex}@{GUEST_EMAIL_DOMAIN}",
        hashed_password=WEB_GUEST_PASSWORD,
        full_name=payload.guest_name,
        phone=payload.guest_phone,
        contact_email=payload.guest_email,
        role="diner",
        preferred_language=payload.locale or "en",
    )
    db.add(guest)
    reservation = save_reservation(db, payload, guest, GUEST_SOURCE, slot)

    return GuestReservationCreated(
        id=reservation.id,
        restaurant_name=reservation.restaurant.name,
        reservation_date=reservation.reservation_date,
        reservation_start=reservation.reservation_start.strftime("%H:%M"),
        party_size=reservation.party_size,
        status=reservation.status,
        guest_name=guest.full_name,
        has_email=guest.contact_email is not None,
    )


def _reservation_for_link(db: Session, token: str) -> Reservation:
    """The guest booking a link points to, or 404 for anything else."""
    reservation_id = read_guest_reservation_token(token)
    reservation = db.get(Reservation, reservation_id) if reservation_id else None
    if reservation is None or not is_web_guest(reservation.user):
        raise HTTPException(status_code=404, detail=_BAD_LINK)
    return reservation


def _can_cancel(reservation: Reservation) -> bool:
    if reservation.status not in _CANCELLABLE:
        return False
    return not slot_has_started(
        reservation.reservation_date,
        time_to_minutes(reservation.reservation_start),
        restaurant_now(reservation.restaurant),
        restaurant_tz(reservation.restaurant),
    )


def _view(reservation: Reservation) -> GuestReservationView:
    restaurant = reservation.restaurant
    return GuestReservationView(
        id=reservation.id,
        restaurant_name=restaurant.name,
        restaurant_slug=restaurant.slug,
        restaurant_phone=restaurant.phone,
        reservation_date=reservation.reservation_date,
        reservation_start=reservation.reservation_start.strftime("%H:%M"),
        party_size=reservation.party_size,
        status=reservation.status,
        guest_name=reservation.user.full_name,
        can_cancel=_can_cancel(reservation),
    )


def look_up_guest_reservation(db: Session, token: str) -> GuestReservationView:
    return _view(_reservation_for_link(db, token))


def cancel_guest_reservation(db: Session, token: str) -> GuestReservationView:
    """Cancel through the private link. Cancelling twice is not an error."""
    reservation = _reservation_for_link(db, token)
    if reservation.status == "cancelled":
        return _view(reservation)
    if not _can_cancel(reservation):
        raise HTTPException(status_code=409, detail=_CANNOT_CANCEL)

    cancel_reservation(db, reservation)
    try:
        from app.services.guest_profile_service import record_status_change

        record_status_change(db, reservation, "cancelled")
    except Exception:
        logger.exception(
            "GuestProfile status_change failed reservation_id=%s", reservation.id
        )
    logger.info("Guest cancelled by link reservation_id=%s", reservation.id)
    return _view(reservation)
