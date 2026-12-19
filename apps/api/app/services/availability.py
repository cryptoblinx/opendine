"""
Reservation availability engine.
Extends existing table-aware logic with:
- configurable slot intervals
- best-fit table assignment
- live same-day table-session awareness
- suggested alternatives
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import or_

import logging

from app.core.timezone import (
    DEFAULT_TZ,
    default_today,
    restaurant_now,
    restaurant_today,
    restaurant_tz,
)
from app.models.restaurant import Restaurant
from app.models.table import Table
from app.models.table_session import TableSession
from app.models.reservation import Reservation
from app.schemas.availability import AvailabilitySlot, AvailabilityResponse

logger = logging.getLogger(__name__)

DEFAULT_SLOT_INTERVAL_MINUTES = 15
MIN_SLOT_INTERVAL_MINUTES = 5
MAX_SLOT_INTERVAL_MINUTES = 60
ACTIVE_SESSION_STATUSES = ("open", "blocked")


def get_dining_duration(restaurant: Restaurant, party_size: int) -> int:
    """Return dining duration in minutes based on party size and restaurant overrides."""
    if party_size <= 2:
        return restaurant.duration_1_2
    if party_size <= 4:
        return restaurant.duration_3_4
    return restaurant.duration_5_plus


def get_slot_interval_minutes(restaurant: Restaurant) -> int:
    interval = getattr(restaurant, "slot_interval_minutes", None)
    if (
        isinstance(interval, int)
        and MIN_SLOT_INTERVAL_MINUTES <= interval <= MAX_SLOT_INTERVAL_MINUTES
    ):
        return interval
    return DEFAULT_SLOT_INTERVAL_MINUTES


def time_to_minutes(t: time) -> int:
    return t.hour * 60 + t.minute


def minutes_to_time(m: int) -> time:
    m = m % (24 * 60)  # handle overnight wrap-around
    return time(m // 60, m % 60)


def slot_has_started(
    target_date: date,
    start_minutes: int,
    now: datetime,
    tz: ZoneInfo = DEFAULT_TZ,
) -> bool:
    """True once a slot's start has passed where the restaurant is (``tz``).

    Every slot on an earlier date has.

    `start_minutes` counts from midnight of `target_date` and passes 24 h for
    the part of a service that runs after midnight, which belongs to the next
    day, so it is added to the date rather than wrapped like `minutes_to_time`.
    Slot times are the restaurant's wall-clock times (the default timezone unless the restaurant sets one),
    whatever zone `now` is given in.
    """
    now = now.astimezone(tz)
    slot_start = datetime.combine(target_date, time(0), tzinfo=tz) + timedelta(
        minutes=start_minutes
    )
    return slot_start < now


def get_open_ranges(restaurant: Restaurant, target_date: date) -> list[tuple[int, int]]:
    """
    Return sorted list of (open_minutes, close_minutes) for the given date.
    Supports multiple service periods per day (e.g. lunch + dinner).
    day_of_week: 0=Monday (Python weekday convention).
    """
    python_weekday = target_date.weekday()  # 0=Monday
    ranges: list[tuple[int, int]] = []
    for h in restaurant.hours:
        if h.day_of_week != python_weekday:
            continue
        if h.is_closed or not h.opens_at or not h.closes_at:
            continue
        open_h, open_m = map(int, h.opens_at.split(":"))
        close_h, close_m = map(int, h.closes_at.split(":"))
        open_mins = open_h * 60 + open_m
        close_mins = close_h * 60 + close_m
        # Handle overnight (e.g., closes at 01:00 next day -> 25*60)
        if close_mins <= open_mins:
            close_mins += 24 * 60
        ranges.append((open_mins, close_mins))
    return sorted(ranges)


def get_active_tables(db: Session, restaurant_id: str, party_size: int) -> list[Table]:
    """
    Return active tables that can accommodate party_size, sorted by best-fit:
    smallest adequate table first.
    """
    return (
        db.query(Table)
        .filter(
            Table.restaurant_id == restaurant_id,
            Table.is_active.is_(True),
            Table.min_capacity <= party_size,
            Table.max_capacity >= party_size,
        )
        .order_by(Table.max_capacity.asc(), Table.min_capacity.asc(), Table.name.asc())
        .all()
    )


def get_conflicting_reservations(
    db: Session,
    restaurant_id: str,
    target_date: date,
    slot_start: time,
    slot_end: time,
    exclude_reservation_id: str | None = None,
) -> list[Reservation]:
    """
    Find reservations that overlap with the given time window.
    Overlap condition: existing.start < new.end AND existing.end > new.start

    Compared in Python, not SQL: an end at or before its start ran past
    midnight (22:00-00:00 is stored with end 00:00), the same rule as the host
    board's `_reservation_overlaps_slot`.
    """
    query = db.query(Reservation).filter(
        Reservation.restaurant_id == restaurant_id,
        Reservation.reservation_date == target_date,
        Reservation.status.in_(["pending", "confirmed"]),
    )
    if exclude_reservation_id:
        query = query.filter(Reservation.id != exclude_reservation_id)
    new_start, new_end = _span_minutes(slot_start, slot_end)
    conflicts = []
    for r in query.all():
        start, end = _span_minutes(r.reservation_start, r.reservation_end)
        if start < new_end and end > new_start:
            conflicts.append(r)
    return conflicts


def _span_minutes(start: time, end: time) -> tuple[int, int]:
    """Start and end in minutes from midnight; an end past midnight goes past 24 h."""
    start_mins, end_mins = time_to_minutes(start), time_to_minutes(end)
    if end_mins <= start_mins:
        end_mins += 24 * 60
    return start_mins, end_mins


def get_conflicting_table_sessions(
    db: Session,
    restaurant_id: str,
    target_date: date,
    slot_start: time,
    slot_end: time,
    *,
    today: date | None = None,
) -> list[TableSession]:
    """
    Same-day live table occupancy conflicts.
    Open/blocked sessions without an end time block until end of day.
    `today` is the restaurant's own date; the default zone's when not given.
    """
    if target_date != (today if today is not None else default_today()):
        return []

    return (
        db.query(TableSession)
        .filter(
            TableSession.restaurant_id == restaurant_id,
            TableSession.session_date == target_date,
            TableSession.status.in_(ACTIVE_SESSION_STATUSES),
            TableSession.session_start < slot_end,
            or_(
                TableSession.session_end.is_(None),
                TableSession.session_end > slot_start,
            ),
        )
        .all()
    )


def _blocked_table_ids_from_conflicts(
    reservation_conflicts: list[Reservation],
    session_conflicts: list[TableSession],
) -> set[str]:
    reserved = {r.table_id for r in reservation_conflicts if r.table_id}
    session_blocked = {s.table_id for s in session_conflicts if s.table_id}
    return reserved.union(session_blocked)


def find_available_table(
    tables: list[Table],
    conflicts: list[Reservation],
    blocked_table_ids: set[str] | None = None,
) -> Table | None:
    """Return best-fit available table given reservation/session conflicts."""
    blocked = (
        _blocked_table_ids_from_conflicts(conflicts, [])
        if blocked_table_ids is None
        else blocked_table_ids
    )
    for table in tables:
        if table.id not in blocked:
            return table
    return None


def _tables_for(
    db: Session, restaurant: Restaurant, party_size: int, zone: str | None
) -> list[Table]:
    """Active tables that fit the party, in the diner's zone when they chose one.

    The zone counts only if the restaurant offers the choice; otherwise it is
    ignored, as if the diner had said they don't mind.
    """
    tables = get_active_tables(db, restaurant.id, party_size)
    if zone and restaurant.diner_zone_choice:
        tables = [t for t in tables if t.zone == zone]
    return tables


def _evaluate_slot(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    party_size: int,
    slot_start: time,
    *,
    exclude_reservation_id: str | None = None,
    zone: str | None = None,
) -> tuple[bool, int, Table | None]:
    duration = get_dining_duration(restaurant, party_size)
    start_mins = time_to_minutes(slot_start)
    slot_end = minutes_to_time(start_mins + duration)

    eligible_tables = _tables_for(db, restaurant, party_size, zone)
    if not eligible_tables:
        return False, 0, None

    reservation_conflicts = get_conflicting_reservations(
        db,
        restaurant.id,
        target_date,
        slot_start,
        slot_end,
        exclude_reservation_id=exclude_reservation_id,
    )
    session_conflicts = get_conflicting_table_sessions(
        db,
        restaurant.id,
        target_date,
        slot_start,
        slot_end,
        today=restaurant_today(restaurant),
    )
    blocked_table_ids = _blocked_table_ids_from_conflicts(
        reservation_conflicts, session_conflicts
    )

    available_tables = [t for t in eligible_tables if t.id not in blocked_table_ids]
    best_fit = available_tables[0] if available_tables else None
    return len(available_tables) > 0, len(available_tables), best_fit


def _suggest_alternatives(
    slots: list[AvailabilitySlot],
    requested_time: time | None = None,
    limit: int = 3,
) -> list[str]:
    available_times = [s.time for s in slots if s.available]
    if not available_times:
        return []
    if requested_time is None:
        return available_times[:limit]

    requested_mins = time_to_minutes(requested_time)
    return sorted(
        available_times,
        key=lambda t_str: abs(
            time_to_minutes(
                time.fromisoformat(t_str if len(t_str) == 8 else f"{t_str}:00")
            )
            - requested_mins
        ),
    )[:limit]


def validate_and_assign_table(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    party_size: int,
    slot_start: time,
    *,
    exclude_reservation_id: str | None = None,
    zone: str | None = None,
) -> tuple[Table, time]:
    """
    Re-validate a single slot before booking save.
    Returns selected best-fit table and computed slot_end.

    Every booking, reschedule and table move passes here. It locks the
    restaurant row until the caller commits, so two requests for the last
    table run one after the other and the second sees the first booking.
    NO KEY UPDATE, not UPDATE: inserts that only reference the restaurant
    (guest profiles, messages) do not wait for it.
    """
    db.get(Restaurant, restaurant.id, with_for_update={"key_share": True})
    open_ranges = get_open_ranges(restaurant, target_date)
    if not open_ranges:
        raise HTTPException(status_code=400, detail="Restaurant is closed on this date")

    duration = get_dining_duration(restaurant, party_size)
    start_mins = time_to_minutes(slot_start)
    end_mins = start_mins + duration
    slot_end = minutes_to_time(end_mins)

    valid_slot = any(
        open_mins <= start_mins and end_mins <= close_mins
        for open_mins, close_mins in open_ranges
    )
    if not valid_slot:
        raise HTTPException(
            status_code=400,
            detail="Requested time is outside restaurant opening hours",
        )

    is_available, _, table = _evaluate_slot(
        db,
        restaurant,
        target_date,
        party_size,
        slot_start,
        exclude_reservation_id=exclude_reservation_id,
        zone=zone,
    )
    if not is_available or table is None:
        availability = compute_availability(
            db, restaurant, target_date, party_size, zone=zone
        )
        suggestions_suffix = ""
        if availability.suggested_alternatives:
            suggestions_suffix = (
                f" Suggested times: {', '.join(availability.suggested_alternatives)}."
            )
        raise HTTPException(
            status_code=409,
            detail=f"No availability for this date and time. Consider joining the waitlist.{suggestions_suffix}",
        )
    return table, slot_end


def _zones_for_party(db: Session, restaurant: Restaurant, party_size: int) -> list[str]:
    """Zones a diner may pick for this group: those with an active table that fits.

    A restaurant's terrace tables may start at 4 people, so a couple offered "Terrace"
    only ever saw "no availability". Empty when the restaurant offers no choice.
    """
    if not restaurant.diner_zone_choice:
        return []
    return sorted(
        {t.zone for t in get_active_tables(db, restaurant.id, party_size) if t.zone}
    )


def compute_availability(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    party_size: int,
    *,
    include_group_alternatives: bool = True,
    zone: str | None = None,
) -> AvailabilityResponse:
    """Compute all slots for a restaurant/date/party_size combination.

    `include_group_alternatives=False` is for computing a sibling's own slots
    from inside group alternatives: a sibling with nothing free would otherwise
    look up the group's alternatives again, and the venues call each other
    without end.
    """
    zones = _zones_for_party(db, restaurant, party_size)

    open_ranges = get_open_ranges(restaurant, target_date)
    if not open_ranges:
        return AvailabilityResponse(
            restaurant_id=restaurant.id,
            date=target_date,
            party_size=party_size,
            zones=zones,
            slots=[],
            suggested_alternatives=[],
        )

    eligible_tables = _tables_for(db, restaurant, party_size, zone)
    if not eligible_tables:
        return AvailabilityResponse(
            restaurant_id=restaurant.id,
            date=target_date,
            party_size=party_size,
            zones=zones,
            slots=[],
            suggested_alternatives=[],
        )

    duration = get_dining_duration(restaurant, party_size)
    interval = get_slot_interval_minutes(restaurant)
    slots: list[AvailabilitySlot] = []
    now = restaurant_now(restaurant)
    tz = restaurant_tz(restaurant)

    for open_mins, close_mins in open_ranges:
        current = open_mins
        # Last possible start: close - duration, and before midnight. A booking
        # may end after midnight, but an arrival after it is not offered
        # validate_and_assign_table refuses it anyway.
        last_start = min(close_mins - duration, 24 * 60 - 1)
        while current <= last_start:
            # A time already gone is not offered at all: at 18:05 the booking
            # page used to list 13:00 as free, and booking it went through.
            if slot_has_started(target_date, current, now, tz):
                current += interval
                continue
            slot_start = minutes_to_time(current)
            is_available, tables_available, _ = _evaluate_slot(
                db,
                restaurant,
                target_date,
                party_size,
                slot_start,
                zone=zone,
            )
            slots.append(
                AvailabilitySlot(
                    time=slot_start.strftime("%H:%M"),
                    available=is_available,
                    tables_available=tables_available,
                )
            )
            current += interval

    # Populate group_alternatives only when no slots available and restaurant is in a group
    group_alternatives = []
    if (
        include_group_alternatives
        and not any(s.available for s in slots)
        and getattr(restaurant, "group_id", None)
    ):
        try:
            from app.services.group_service import (
                get_group_alternatives,
            )  # lazy to avoid circular import

            group_alternatives = get_group_alternatives(
                db=db,
                source_restaurant=restaurant,
                group_id=restaurant.group_id,
                req_date=target_date,
                party_size=party_size,
            )
        except Exception:
            logger.warning(
                "Failed to fetch group alternatives for restaurant %s",
                restaurant.id,
                exc_info=True,
            )

    return AvailabilityResponse(
        restaurant_id=restaurant.id,
        date=target_date,
        party_size=party_size,
        zones=zones,
        slots=slots,
        suggested_alternatives=_suggest_alternatives(slots),
        group_alternatives=group_alternatives,
    )
