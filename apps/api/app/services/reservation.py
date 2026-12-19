"""Reservation creation and lifecycle service helpers."""

from __future__ import annotations

from datetime import date, time
import logging

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.timezone import restaurant_now, restaurant_today, restaurant_tz
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.reservation import ReservationCreate
from app.services.availability import (
    slot_has_started,
    time_to_minutes,
    validate_and_assign_table,
)

logger = logging.getLogger(__name__)


def parse_time(t_str: str) -> time:
    hour, minute = map(int, t_str.split(":"))
    return time(hour, minute)


def _log_refusal(
    reason: str,
    status_code: int,
    payload: ReservationCreate,
    source: str,
    restaurant: Restaurant | None,
) -> None:
    """One line per refused booking, so production logs say where and why.

    Several refusals share one public message; the reason code here is how
    they are told apart. Only what the refusal was about is logged: never the
    guest, their notes or their special requests.
    """
    logger.warning(
        "booking refused: reason=%s status=%s restaurant=%s slug=%s date=%s "
        "start=%s party=%s source=%s",
        reason,
        status_code,
        payload.restaurant_id,
        restaurant.slug if restaurant else "-",
        payload.reservation_date,
        payload.reservation_start,
        payload.party_size,
        source,
    )


def restaurant_accepts_reservations(restaurant: "Restaurant | None") -> bool:
    """May this restaurant take a new booking at all?

    The same question `create_reservation` asks before anything else, pulled
    out so availability can ask it too. It could not, and on a live call the
    concierge offered a table at 8:45pm, took the name, got an explicit yes and
    only then discovered the restaurant was suspended — leaving it to escalate
    a booking it had effectively promised.

    Not about a particular slot: this is "is this restaurant open for business".
    """
    if restaurant is None or not restaurant.is_active:
        return False
    return restaurant.approval_status == "approved"


def create_reservation(
    db: Session,
    payload: ReservationCreate,
    user: User,
    source: str = "app",
    *,
    by_restaurant_staff: bool = False,
) -> Reservation:
    """Book a table.

    `by_restaurant_staff` is for the restaurant's own panel users, decided by
    the caller from the login's access, never from `source`: any diner can send
    source="walk_in". Staff may record a time that has already started today,
    such as a walk-in seated at 20:07 entered as 20:00.
    """
    slot = check_booking(db, payload, source, by_restaurant_staff=by_restaurant_staff)
    return save_reservation(db, payload, user, source, slot)


class BookableSlot:
    """A table found free for a booking that passed every rule."""

    def __init__(
        self, table_id: str, start: time, end: time, zone: str | None = None
    ) -> None:
        self.table_id = table_id
        self.start = start
        self.end = end
        self.zone = zone  # what the diner asked for, if the restaurant offers it


def check_booking(
    db: Session,
    payload: ReservationCreate,
    source: str,
    *,
    by_restaurant_staff: bool = False,
) -> BookableSlot:
    """Every rule a new booking must pass, and the table it gets.

    Writes nothing, so a caller can refuse a booking without leaving anything
    behind (the guest path creates its guest row only after this passes).
    """
    restaurant = db.get(Restaurant, payload.restaurant_id)
    if not restaurant or not restaurant.is_active:
        _log_refusal("restaurant_not_found", 404, payload, source, restaurant)
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if restaurant.approval_status != "approved":
        _log_refusal(
            f"not_approved({restaurant.approval_status})",
            400,
            payload,
            source,
            restaurant,
        )
        raise HTTPException(
            status_code=400, detail="Restaurant is not accepting reservations"
        )

    # Reject past dates explicitly — the concierge path already guarded
    # this; the app path did not.
    if payload.reservation_date < restaurant_today(restaurant):
        _log_refusal("past_date", 422, payload, source, restaurant)
        raise HTTPException(
            status_code=422, detail="Cannot create reservations on past dates"
        )

    slot_start = parse_time(payload.reservation_start)
    # And times already gone today. Availability no longer offers them, but a
    # page left open, the agent API or the concierge can still ask for one.
    # The start is read as a time on the booking's own date, as
    # validate_and_assign_table reads it: a start after midnight of a late
    # service (which availability lists) can't be booked either way, and
    # predates this check.
    if not by_restaurant_staff and slot_has_started(
        payload.reservation_date,
        time_to_minutes(slot_start),
        restaurant_now(restaurant),
        restaurant_tz(restaurant),
    ):
        _log_refusal("past_time", 422, payload, source, restaurant)
        raise HTTPException(
            status_code=422,
            detail="Cannot create reservations for a time that has already passed",
        )
    try:
        table, slot_end = validate_and_assign_table(
            db,
            restaurant,
            payload.reservation_date,
            payload.party_size,
            slot_start,
            zone=payload.zone,
        )
    except HTTPException as exc:
        # Closed that day, outside opening hours, or no table free. The
        # messages are generic, so the detail itself is the reason.
        _log_refusal(
            f"unavailable({exc.detail})", exc.status_code, payload, source, restaurant
        )
        raise
    zone = payload.zone if restaurant.diner_zone_choice else None
    return BookableSlot(table.id, slot_start, slot_end, zone)


def save_reservation(
    db: Session,
    payload: ReservationCreate,
    user: User,
    source: str,
    slot: BookableSlot,
) -> Reservation:
    """Store a booking that check_booking accepted, then confirm it."""
    reservation = Reservation(
        restaurant_id=payload.restaurant_id,
        user_id=user.id,
        table_id=slot.table_id,
        party_size=payload.party_size,
        reservation_date=payload.reservation_date,
        reservation_start=slot.start,
        reservation_end=slot.end,
        status="confirmed",
        notes=payload.notes,
        special_requests=payload.special_requests,
        requested_zone=slot.zone,
        source=source,
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)

    # Best effort only: notification failures must not block booking creation.
    try:
        from app.services.notification_service import send_reservation_confirmation

        send_reservation_confirmation(db, reservation)
    except Exception:
        logger.exception(
            "Reservation confirmation dispatch failed reservation_id=%s", reservation.id
        )

    try:
        from app.services.guest_profile_service import record_reservation_created

        record_reservation_created(db, reservation)
    except Exception:
        logger.exception("GuestProfile create failed reservation_id=%s", reservation.id)

    return reservation


def cancel_reservation(db: Session, reservation: Reservation) -> Reservation:
    """
    Cancel a reservation and fire the cancellation notification.
    Call this from routers instead of mutating the status directly.
    """
    reservation.status = "cancelled"
    db.commit()
    db.refresh(reservation)

    # Best effort only: notification failures must not block cancellation.
    try:
        from app.services.notification_service import send_cancellation_notice

        send_cancellation_notice(db, reservation)
    except Exception:
        logger.exception(
            "Reservation cancellation dispatch failed reservation_id=%s", reservation.id
        )

    return reservation


def reschedule_reservation(
    db: Session,
    reservation: Reservation,
    *,
    new_date: date | None = None,
    new_start: str | None = None,
    new_party_size: int | None = None,
    special_requests: str | None = None,
) -> Reservation:
    """Change a booking IN PLACE: same row, same id, never cancel-and-recreate.

    The WhatsApp assistant used to cancel the booking and create a new one.
    Staff then saw a stray "Cancelada" row beside every change, the diner got a
    cancellation notice for a booking they still had, and because the cancel
    was committed before the new slot was checked, a change to a full slot
    lost the original booking outright.

    The new slot is validated first, ignoring this booking's own table
    (`exclude_reservation_id`); if it is taken the HTTPException propagates and
    NOTHING has been changed. A notes-only change never touches availability.
    Unknown values (None) keep the booking's current ones.
    """
    target_date = new_date or reservation.reservation_date
    slot_start = parse_time(new_start) if new_start else reservation.reservation_start
    party_size = new_party_size or reservation.party_size

    slot_changed = (
        target_date != reservation.reservation_date
        or slot_start != reservation.reservation_start
        or party_size != reservation.party_size
    )
    notes_changed = (
        special_requests is not None
        and special_requests != reservation.special_requests
    )
    if not slot_changed and not notes_changed:
        return reservation

    if slot_changed:
        restaurant = db.get(Restaurant, reservation.restaurant_id)
        if target_date < restaurant_today(restaurant):
            raise HTTPException(
                status_code=422, detail="Cannot move reservations to past dates"
            )
        # Only a move is refused: changing the party of a booking already under
        # way ("we're 3 now") moves it nowhere.
        moved = (
            target_date != reservation.reservation_date
            or slot_start != reservation.reservation_start
        )
        if moved and slot_has_started(
            target_date,
            time_to_minutes(slot_start),
            restaurant_now(restaurant),
            restaurant_tz(restaurant),
        ):
            raise HTTPException(
                status_code=422,
                detail="Cannot move reservations to a time that has already passed",
            )
        table, slot_end = validate_and_assign_table(
            db,
            restaurant,
            target_date,
            party_size,
            slot_start,
            exclude_reservation_id=reservation.id,
            zone=reservation.requested_zone,
        )
        reservation.table_id = table.id
        reservation.reservation_date = target_date
        reservation.reservation_start = slot_start
        reservation.reservation_end = slot_end
        reservation.party_size = party_size

    if notes_changed:
        reservation.special_requests = special_requests

    db.commit()
    db.refresh(reservation)

    # Best effort only, as for create/cancel: one "updated" notice, not a
    # cancellation plus a new confirmation.
    try:
        from app.services.notification_service import send_reservation_update

        send_reservation_update(db, reservation)
    except Exception:
        logger.exception(
            "Reservation update dispatch failed reservation_id=%s", reservation.id
        )

    return reservation
