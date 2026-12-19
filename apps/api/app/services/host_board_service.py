from datetime import date, time
from math import floor
from typing import Optional, cast

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import restaurant_now, restaurant_today
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.restaurant import RestaurantStaff
from app.models.table import Table
from app.models.table_session import TableSession
from app.models.table_server_assignment import TableServerAssignment
from app.models.waitlist import WaitlistEntry
from app.schemas.host_board import (
    AssignmentSource,
    HostBoardAssignmentRead,
    HostBoardBlockedTableReason,
    HostBoardDataResponse,
    HostBoardInspectionResponse,
    HostBoardMoveReservationRequest,
    HostBoardRecommendedTable,
    HostBoardReservationSummary,
    HostBoardServiceWindow,
    HostBoardSessionSummary,
    HostBoardSlot,
    HostBoardTableSummary,
    HostBoardUpsertAssignmentRequest,
    HostService,
    SlotState,
    TableBoardState,
)
from app.services.availability import (
    ACTIVE_SESSION_STATUSES,
    _blocked_table_ids_from_conflicts,
    compute_availability,
    get_active_tables,
    get_conflicting_reservations,
    get_conflicting_table_sessions,
    get_dining_duration,
    get_open_ranges,
    get_slot_interval_minutes,
    minutes_to_time,
    time_to_minutes,
    validate_and_assign_table,
)


SERVICE_CUTOFF_MINUTES = 17 * 60
BLOCKING_RESERVATION_STATUSES = {"pending", "confirmed"}
VISIBLE_RESERVATION_STATUSES = {"pending", "confirmed", "completed", "no_show"}
ASSIGNABLE_STAFF_ROLES = {"server", "manager"}


def parse_hhmm(value: str) -> time:
    try:
        hour, minute = value.split(":")
        h, m = int(hour), int(minute)
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
        return time(h, m)
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail="time must be in HH:MM format"
        ) from exc


def _format_hhmm(value: Optional[time]) -> Optional[str]:
    if value is None:
        return None
    return value.strftime("%H:%M")


def _build_service_windows(
    open_ranges: list[tuple[int, int]],
) -> list[HostBoardServiceWindow]:
    windows: dict[str, tuple[int, int]] = {}
    for open_mins, close_mins in open_ranges:
        midpoint = (open_mins + close_mins) / 2
        key = "lunch" if midpoint < SERVICE_CUTOFF_MINUTES else "dinner"
        if key not in windows:
            windows[key] = (open_mins, close_mins)
            continue
        curr_open, curr_close = windows[key]
        windows[key] = (min(curr_open, open_mins), max(curr_close, close_mins))

    ordered: list[HostBoardServiceWindow] = []
    for key in ("lunch", "dinner"):
        if key not in windows:
            continue
        open_mins, close_mins = windows[key]
        ordered.append(
            HostBoardServiceWindow(
                key=key,  # type: ignore[arg-type]
                label="Lunch" if key == "lunch" else "Dinner",
                start=minutes_to_time(open_mins).strftime("%H:%M"),
                end=minutes_to_time(close_mins).strftime("%H:%M"),
            )
        )
    return ordered


def _service_key_for_range(open_mins: int, close_mins: int) -> HostService:
    midpoint = (open_mins + close_mins) / 2
    return "lunch" if midpoint < SERVICE_CUTOFF_MINUTES else "dinner"


def _filter_ranges_by_service(
    open_ranges: list[tuple[int, int]], service: HostService
) -> list[tuple[int, int]]:
    if service == "all":
        return open_ranges
    return [
        (open_mins, close_mins)
        for open_mins, close_mins in open_ranges
        if _service_key_for_range(open_mins, close_mins) == service
    ]


def _is_time_in_ranges(minute_value: int, ranges: list[tuple[int, int]]) -> bool:
    return any(
        open_mins <= minute_value < close_mins for open_mins, close_mins in ranges
    )


def _reservation_overlaps_slot(
    reservation: Reservation,
    slot_start_minutes: int,
    slot_end_minutes: int,
    *,
    require_blocking_status: bool = True,
) -> bool:
    if (
        require_blocking_status
        and reservation.status not in BLOCKING_RESERVATION_STATUSES
    ):
        return False
    start_mins = time_to_minutes(reservation.reservation_start)
    end_mins = time_to_minutes(reservation.reservation_end)
    if end_mins <= start_mins:
        end_mins += 24 * 60
    return start_mins < slot_end_minutes and end_mins > slot_start_minutes


def _session_overlaps_slot(
    session: TableSession, slot_start_minutes: int, slot_end_minutes: int
) -> bool:
    if session.status not in ACTIVE_SESSION_STATUSES:
        return False
    start_mins = time_to_minutes(session.session_start)
    end_mins = time_to_minutes(session.session_end) if session.session_end else 24 * 60
    if end_mins <= start_mins:
        end_mins += 24 * 60
    return start_mins < slot_end_minutes and end_mins > slot_start_minutes


def _matches_zone(table: Table, zone_filter: Optional[str]) -> bool:
    if not zone_filter:
        return True
    if zone_filter == "__none__":
        return table.zone is None
    return table.zone == zone_filter


def _table_state_for_day(
    table: Table,
    target_date: date,
    reservations: list[Reservation],
    sessions: list[TableSession],
) -> tuple[TableBoardState, Optional[str]]:
    if not table.is_active:
        return "inactive", None

    table_sessions = [
        s
        for s in sessions
        if s.table_id == table.id and s.status in ACTIVE_SESSION_STATUSES
    ]
    if any(s.status == "blocked" for s in table_sessions):
        return "session_blocked", None
    if table_sessions:
        return "session_open", None

    date_reference_minutes = 0
    if target_date == restaurant_today(table.restaurant):
        now = restaurant_now(table.restaurant).time()
        date_reference_minutes = time_to_minutes(now)
        if any(
            _reservation_overlaps_slot(
                r, date_reference_minutes, date_reference_minutes + 1
            )
            for r in reservations
            if r.table_id == table.id
        ):
            return "reserved", None

    next_reservation = sorted(
        [
            r
            for r in reservations
            if r.table_id == table.id
            and r.status in BLOCKING_RESERVATION_STATUSES
            and time_to_minutes(r.reservation_start) >= date_reference_minutes
        ],
        key=lambda r: (r.reservation_start, r.created_at),
    )
    if next_reservation:
        return "free", next_reservation[0].reservation_start.strftime("%H:%M")
    return "free", None


def _slot_state(total_tables: int, available_tables: int) -> SlotState:
    if total_tables <= 0:
        return "full"
    if available_tables <= 0:
        return "full"
    threshold = max(1, floor(total_tables * 0.25))
    if available_tables <= threshold:
        return "limited"
    return "available"


def _slot_reason(
    *,
    state: SlotState,
    total_tables: int,
    blocked_by_reservations: int,
    blocked_by_sessions: int,
) -> Optional[str]:
    if total_tables == 0:
        return "No active tables match current filters"
    if state == "closed":
        return "Outside selected service window"
    if state == "full":
        if blocked_by_reservations and blocked_by_sessions:
            return (
                f"Blocked by {blocked_by_reservations} reservation(s) "
                f"and {blocked_by_sessions} active session(s)"
            )
        if blocked_by_sessions:
            return f"Blocked by {blocked_by_sessions} active session(s)"
        if blocked_by_reservations:
            return f"Blocked by {blocked_by_reservations} reservation(s)"
        return "All matching tables are occupied"
    if state == "limited":
        return (
            f"Limited: {blocked_by_reservations} reservation block(s), "
            f"{blocked_by_sessions} active session block(s)"
        )
    return None


def _recommended_tables_for_slot(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    slot_time: time,
    *,
    party_size: int,
    zone_filter: Optional[str] = None,
    exclude_reservation_id: Optional[str] = None,
) -> tuple[list[Table], list[Reservation], list[TableSession], bool]:
    open_ranges = get_open_ranges(restaurant, target_date)
    slot_start_mins = time_to_minutes(slot_time)
    is_open = _is_time_in_ranges(slot_start_mins, open_ranges)
    if not is_open:
        return [], [], [], False

    eligible_tables = get_active_tables(db, restaurant.id, party_size)
    eligible_tables = [
        table for table in eligible_tables if _matches_zone(table, zone_filter)
    ]
    if not eligible_tables:
        return [], [], [], True

    duration = get_dining_duration(restaurant, party_size)
    slot_end = minutes_to_time(slot_start_mins + duration)
    reservation_conflicts = get_conflicting_reservations(
        db,
        restaurant.id,
        target_date,
        slot_time,
        slot_end,
        exclude_reservation_id=exclude_reservation_id,
    )
    session_conflicts = get_conflicting_table_sessions(
        db,
        restaurant.id,
        target_date,
        slot_time,
        slot_end,
        today=restaurant_today(restaurant),
    )
    blocked_table_ids = _blocked_table_ids_from_conflicts(
        reservation_conflicts, session_conflicts
    )
    recommended_tables = [
        table for table in eligible_tables if table.id not in blocked_table_ids
    ]
    return recommended_tables, reservation_conflicts, session_conflicts, True


def _load_board_day_entities(
    db: Session,
    restaurant_id: str,
    target_date: date,
) -> tuple[list[Table], list[Reservation], list[TableSession]]:
    tables = (
        db.query(Table)
        .filter(Table.restaurant_id == restaurant_id)
        .order_by(Table.zone.asc(), Table.name.asc())
        .all()
    )
    reservations = (
        db.query(Reservation)
        .options(joinedload(Reservation.user), joinedload(Reservation.table))
        .filter(
            Reservation.restaurant_id == restaurant_id,
            Reservation.reservation_date == target_date,
            Reservation.status.in_(list(VISIBLE_RESERVATION_STATUSES)),
        )
        .order_by(Reservation.reservation_start.asc(), Reservation.created_at.asc())
        .all()
    )
    sessions = (
        db.query(TableSession)
        .filter(
            TableSession.restaurant_id == restaurant_id,
            TableSession.session_date == target_date,
        )
        .order_by(TableSession.session_start.asc())
        .all()
    )
    return tables, reservations, sessions


def _assignment_service_candidates(service: HostService) -> list[HostService]:
    if service in ("lunch", "dinner"):
        return [service, "all"]
    return ["all"]


def _load_assignment_map(
    db: Session,
    restaurant_id: str,
    assignment_date: date,
    service: HostService,
) -> dict[str, TableServerAssignment]:
    candidates = _assignment_service_candidates(service)
    assignments = (
        db.query(TableServerAssignment)
        .options(
            joinedload(TableServerAssignment.staff_member).joinedload(
                RestaurantStaff.user
            ),
            joinedload(TableServerAssignment.table),
        )
        .filter(
            TableServerAssignment.restaurant_id == restaurant_id,
            TableServerAssignment.assignment_date == assignment_date,
            TableServerAssignment.service.in_(candidates),
        )
        .all()
    )

    priority = {candidate: index for index, candidate in enumerate(candidates)}
    mapped: dict[str, TableServerAssignment] = {}
    for assignment in assignments:
        existing = mapped.get(assignment.table_id)
        if not existing:
            mapped[assignment.table_id] = assignment
            continue
        existing_priority = priority.get(existing.service, 99)
        next_priority = priority.get(assignment.service, 99)
        if next_priority < existing_priority:
            mapped[assignment.table_id] = assignment
    return mapped


def _assignment_to_read(assignment: TableServerAssignment) -> HostBoardAssignmentRead:
    return HostBoardAssignmentRead(
        id=assignment.id,
        restaurant_id=assignment.restaurant_id,
        table_id=assignment.table_id,
        table_name=assignment.table.name if assignment.table else assignment.table_id,
        staff_id=assignment.staff_id,
        staff_name=(
            assignment.staff_member.user.full_name
            if assignment.staff_member and assignment.staff_member.user
            else assignment.staff_id
        ),
        assignment_date=assignment.assignment_date,
        service=cast(HostService, assignment.service),
        source=cast(AssignmentSource, assignment.source),
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


def get_host_board_data(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    *,
    service: HostService = "all",
    party_size_filter: Optional[int] = None,
    zone_filter: Optional[str] = None,
) -> HostBoardDataResponse:
    open_ranges = get_open_ranges(restaurant, target_date)
    interval = get_slot_interval_minutes(restaurant)
    service_windows = _build_service_windows(open_ranges)
    selected_ranges = _filter_ranges_by_service(open_ranges, service)

    tables, reservations, sessions = _load_board_day_entities(
        db, restaurant.id, target_date
    )
    assignment_map = _load_assignment_map(db, restaurant.id, target_date, service)
    filtered_tables = [
        t
        for t in tables
        if t.is_active
        and _matches_zone(t, zone_filter)
        and (
            party_size_filter is None
            or (t.min_capacity <= party_size_filter <= t.max_capacity)
        )
    ]
    table_ids = {t.id for t in filtered_tables}

    slots: list[HostBoardSlot] = []
    if selected_ranges:
        timeline_start = min(open_mins for open_mins, _ in selected_ranges)
        timeline_end = max(close_mins for _, close_mins in selected_ranges)
        current = timeline_start
        while current < timeline_end:
            slot_end = current + interval
            in_service = _is_time_in_ranges(current, selected_ranges)

            if not in_service:
                slots.append(
                    HostBoardSlot(
                        time=minutes_to_time(current).strftime("%H:%M"),
                        state="closed",
                        available_tables=0,
                        total_tables=0,
                        blocked_tables=0,
                        blocked_by_reservations=0,
                        blocked_by_sessions=0,
                        reservation_count=0,
                        reason="Outside selected service window",
                    )
                )
                current += interval
                continue

            reservation_conflicts = [
                r
                for r in reservations
                if r.table_id
                and _reservation_overlaps_slot(
                    r,
                    current,
                    slot_end,
                    require_blocking_status=True,
                )
            ]
            session_conflicts = [
                s
                for s in sessions
                if s.table_id and _session_overlaps_slot(s, current, slot_end)
            ]
            blocked_by_reservation_ids = {
                r.table_id for r in reservation_conflicts if r.table_id
            } & table_ids
            blocked_by_session_ids = {
                s.table_id for s in session_conflicts if s.table_id
            } & table_ids
            blocked_ids = blocked_by_reservation_ids | blocked_by_session_ids
            total_tables = len(filtered_tables)
            available_tables = max(0, total_tables - len(blocked_ids))
            state = _slot_state(total_tables, available_tables)

            slots.append(
                HostBoardSlot(
                    time=minutes_to_time(current).strftime("%H:%M"),
                    state=state,
                    available_tables=available_tables,
                    total_tables=total_tables,
                    blocked_tables=len(blocked_ids),
                    blocked_by_reservations=len(blocked_by_reservation_ids),
                    blocked_by_sessions=len(blocked_by_session_ids),
                    reservation_count=len(reservation_conflicts),
                    reason=_slot_reason(
                        state=state,
                        total_tables=total_tables,
                        blocked_by_reservations=len(blocked_by_reservation_ids),
                        blocked_by_sessions=len(blocked_by_session_ids),
                    ),
                )
            )
            current += interval

    sections = sorted(
        {(t.zone if t.zone else "__none__") for t in tables if t.is_active}
    )
    table_summaries: list[HostBoardTableSummary] = []
    for table in tables:
        current_state, next_reservation_time = _table_state_for_day(
            table, target_date, reservations, sessions
        )
        assignment = assignment_map.get(table.id)
        assigned_server_name = None
        assigned_server_id = None
        assignment_service = None
        assignment_source = None
        if assignment:
            assigned_server_name = (
                assignment.staff_member.user.full_name
                if assignment.staff_member and assignment.staff_member.user
                else assignment.staff_id
            )
            assigned_server_id = assignment.staff_id
            assignment_service = cast(HostService, assignment.service)
            assignment_source = cast(AssignmentSource, assignment.source)
        table_summaries.append(
            HostBoardTableSummary(
                id=table.id,
                name=table.name,
                min_capacity=table.min_capacity,
                max_capacity=table.max_capacity,
                zone=table.zone,
                is_active=table.is_active,
                current_state=current_state,
                next_reservation_time=next_reservation_time,
                assigned_server_id=assigned_server_id,
                assigned_server=assigned_server_name,
                assignment_service=assignment_service,
                assignment_source=assignment_source,
            )
        )

    reservation_summaries = [
        HostBoardReservationSummary(
            id=r.id,
            table_id=r.table_id,
            reservation_start=r.reservation_start.strftime("%H:%M"),
            reservation_end=r.reservation_end.strftime("%H:%M"),
            party_size=r.party_size,
            status=r.status,
            source=r.source,
            guest_name=r.user.full_name if r.user else None,
            guest_phone=r.user.phone if r.user else None,
            notes=r.notes,
            requested_zone=r.requested_zone,
        )
        for r in reservations
    ]
    session_summaries = [
        HostBoardSessionSummary(
            id=s.id,
            table_id=s.table_id,
            reservation_id=s.reservation_id,
            session_start=s.session_start.strftime("%H:%M"),
            session_end=_format_hhmm(s.session_end),
            status=s.status,
        )
        for s in sessions
    ]

    waitlist_count = (
        db.query(WaitlistEntry)
        .filter(
            WaitlistEntry.restaurant_id == restaurant.id,
            WaitlistEntry.requested_date == target_date,
            WaitlistEntry.status.in_(["waiting", "notified"]),
        )
        .count()
    )

    return HostBoardDataResponse(
        restaurant_id=restaurant.id,
        date=target_date,
        service=service,
        slot_interval_minutes=interval,
        party_size_filter=party_size_filter,
        zone_filter=zone_filter,
        services=service_windows,
        sections=sections,
        slots=slots,
        tables=table_summaries,
        reservations=reservation_summaries,
        sessions=session_summaries,
        waitlist_count=waitlist_count,
    )


def inspect_slot(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    slot_time: time,
    *,
    party_size: int,
    zone_filter: Optional[str] = None,
    exclude_reservation_id: Optional[str] = None,
) -> HostBoardInspectionResponse:
    open_ranges = get_open_ranges(restaurant, target_date)
    slot_start_mins = time_to_minutes(slot_time)
    is_open = _is_time_in_ranges(slot_start_mins, open_ranges)
    eligible_tables = [
        table
        for table in get_active_tables(db, restaurant.id, party_size)
        if _matches_zone(table, zone_filter)
    ]

    recommended_tables, reservation_conflicts, session_conflicts, _ = (
        _recommended_tables_for_slot(
            db,
            restaurant,
            target_date,
            slot_time,
            party_size=party_size,
            zone_filter=zone_filter,
            exclude_reservation_id=exclude_reservation_id,
        )
    )
    blocked_table_ids = _blocked_table_ids_from_conflicts(
        reservation_conflicts, session_conflicts
    )

    total_tables = len(eligible_tables)
    available_tables = len(recommended_tables)
    slot_state: SlotState
    reason: Optional[str] = None
    if not is_open:
        slot_state = "closed"
        reason = "Restaurant is closed at this time"
    elif total_tables == 0:
        slot_state = "full"
        reason = "No tables match the selected party size/zone"
    else:
        slot_state = _slot_state(total_tables, available_tables)
        if slot_state == "full":
            reservation_block_count = len(
                {r.table_id for r in reservation_conflicts if r.table_id}
            )
            session_block_count = len(
                {s.table_id for s in session_conflicts if s.table_id}
            )
            reason = _slot_reason(
                state="full",
                total_tables=total_tables,
                blocked_by_reservations=reservation_block_count,
                blocked_by_sessions=session_block_count,
            )

    blocked_details: list[HostBoardBlockedTableReason] = []
    if eligible_tables and blocked_table_ids:
        reservation_by_table: dict[str, Reservation] = {}
        for reservation in reservation_conflicts:
            if (
                reservation.table_id
                and reservation.table_id not in reservation_by_table
            ):
                reservation_by_table[reservation.table_id] = reservation

        session_by_table: dict[str, TableSession] = {}
        for session in session_conflicts:
            if session.table_id and session.table_id not in session_by_table:
                session_by_table[session.table_id] = session

        for table in eligible_tables:
            if table.id not in blocked_table_ids:
                continue
            blocked_reservation = reservation_by_table.get(table.id)
            blocked_session = session_by_table.get(table.id)
            if blocked_session:
                blocked_details.append(
                    HostBoardBlockedTableReason(
                        table_id=table.id,
                        table_name=table.name,
                        reason=(
                            "blocked_by_active_session"
                            if blocked_session.status == "blocked"
                            else "occupied_by_active_session"
                        ),
                        session_id=blocked_session.id,
                    )
                )
                continue
            blocked_details.append(
                HostBoardBlockedTableReason(
                    table_id=table.id,
                    table_name=table.name,
                    reason="occupied_by_reservation",
                    reservation_id=blocked_reservation.id
                    if blocked_reservation
                    else None,
                )
            )

    availability = compute_availability(db, restaurant, target_date, party_size)
    requested_minutes = time_to_minutes(slot_time)
    alternative_candidates: list[str] = []
    for slot in availability.slots:
        if not slot.available:
            continue
        if slot.time == slot_time.strftime("%H:%M"):
            continue
        if zone_filter:
            slot_candidate = parse_hhmm(slot.time)
            quick_recommended, _, _, quick_open = _recommended_tables_for_slot(
                db,
                restaurant,
                target_date,
                slot_candidate,
                party_size=party_size,
                zone_filter=zone_filter,
                exclude_reservation_id=exclude_reservation_id,
            )
            if not quick_open or not quick_recommended:
                continue
        alternative_candidates.append(slot.time)

    alternatives = sorted(
        alternative_candidates,
        key=lambda item: abs(time_to_minutes(parse_hhmm(item)) - requested_minutes),
    )[:4]

    return HostBoardInspectionResponse(
        restaurant_id=restaurant.id,
        date=target_date,
        time=slot_time.strftime("%H:%M"),
        party_size=party_size,
        zone_filter=zone_filter,
        is_available=slot_state in ("available", "limited"),
        slot_state=slot_state,
        reason=reason,
        recommended_tables=[
            HostBoardRecommendedTable(
                id=table.id,
                name=table.name,
                min_capacity=table.min_capacity,
                max_capacity=table.max_capacity,
                zone=table.zone,
            )
            for table in recommended_tables
        ],
        alternative_times=alternatives,
        blocked_tables=blocked_details,
    )


def move_reservation(
    db: Session,
    restaurant: Restaurant,
    reservation: Reservation,
    payload: HostBoardMoveReservationRequest,
) -> Reservation:
    target_party_size = payload.party_size or reservation.party_size
    target_start = parse_hhmm(payload.reservation_start)

    auto_table, slot_end = validate_and_assign_table(
        db,
        restaurant,
        payload.reservation_date,
        target_party_size,
        target_start,
        exclude_reservation_id=reservation.id,
    )

    target_table = auto_table
    if payload.table_id:
        table = db.get(Table, payload.table_id)
        if not table or table.restaurant_id != restaurant.id:
            raise HTTPException(status_code=404, detail="Table not found")
        if not table.is_active:
            raise HTTPException(status_code=400, detail="Selected table is inactive")
        if not (table.min_capacity <= target_party_size <= table.max_capacity):
            raise HTTPException(
                status_code=400, detail="Selected table cannot fit party size"
            )

        reservation_conflicts = get_conflicting_reservations(
            db,
            restaurant.id,
            payload.reservation_date,
            target_start,
            slot_end,
            exclude_reservation_id=reservation.id,
        )
        session_conflicts = get_conflicting_table_sessions(
            db,
            restaurant.id,
            payload.reservation_date,
            target_start,
            slot_end,
            today=restaurant_today(restaurant),
        )
        blocked_table_ids = _blocked_table_ids_from_conflicts(
            reservation_conflicts, session_conflicts
        )
        if table.id in blocked_table_ids:
            raise HTTPException(
                status_code=409,
                detail="Selected table is blocked at this time",
            )
        target_table = table

    reservation.reservation_date = payload.reservation_date
    reservation.reservation_start = target_start
    reservation.reservation_end = slot_end
    reservation.party_size = target_party_size
    reservation.table_id = target_table.id
    db.commit()
    db.refresh(reservation)
    return reservation


def _validate_assignable_staff(
    db: Session,
    *,
    restaurant_id: str,
    staff_id: str,
) -> RestaurantStaff:
    staff = db.get(RestaurantStaff, staff_id)
    if not staff or staff.restaurant_id != restaurant_id:
        raise HTTPException(status_code=404, detail="Staff member not found")
    if not staff.is_active:
        raise HTTPException(status_code=400, detail="Staff member is inactive")
    if staff.role not in ASSIGNABLE_STAFF_ROLES:
        allowed = ", ".join(sorted(ASSIGNABLE_STAFF_ROLES))
        raise HTTPException(
            status_code=400,
            detail=f"Staff role '{staff.role}' cannot be assigned to tables (allowed: {allowed})",
        )
    return staff


def list_assignments(
    db: Session,
    *,
    restaurant_id: str,
    assignment_date: date,
    service: HostService,
) -> list[HostBoardAssignmentRead]:
    assignment_map = _load_assignment_map(db, restaurant_id, assignment_date, service)
    ordered = sorted(
        assignment_map.values(),
        key=lambda item: (
            item.table.name if item.table else "",
            item.table_id,
        ),
    )
    return [_assignment_to_read(assignment) for assignment in ordered]


def upsert_assignment(
    db: Session,
    *,
    restaurant: Restaurant,
    table_id: str,
    payload: HostBoardUpsertAssignmentRequest,
) -> HostBoardAssignmentRead:
    table = db.get(Table, table_id)
    if not table or table.restaurant_id != restaurant.id:
        raise HTTPException(status_code=404, detail="Table not found")
    if not table.is_active:
        raise HTTPException(status_code=400, detail="Cannot assign inactive table")

    staff = _validate_assignable_staff(
        db,
        restaurant_id=restaurant.id,
        staff_id=payload.staff_id,
    )

    assignment = (
        db.query(TableServerAssignment)
        .filter(
            TableServerAssignment.restaurant_id == restaurant.id,
            TableServerAssignment.table_id == table.id,
            TableServerAssignment.assignment_date == payload.assignment_date,
            TableServerAssignment.service == payload.service,
        )
        .first()
    )
    if payload.service == "all":
        # A whole-day choice by hand outranks the automatic split for that table:
        # otherwise the automatic lunch or dinner row would still show over it.
        db.query(TableServerAssignment).filter(
            TableServerAssignment.restaurant_id == restaurant.id,
            TableServerAssignment.table_id == table.id,
            TableServerAssignment.assignment_date == payload.assignment_date,
            TableServerAssignment.source == "auto",
        ).delete(synchronize_session=False)
    if assignment:
        assignment.staff_id = staff.id
        assignment.source = "manual"
    else:
        assignment = TableServerAssignment(
            restaurant_id=restaurant.id,
            table_id=table.id,
            staff_id=staff.id,
            assignment_date=payload.assignment_date,
            service=payload.service,
            source="manual",
        )
        db.add(assignment)
    db.commit()
    db.refresh(assignment)

    staff_name = staff.user.full_name if staff.user is not None else staff.id
    return HostBoardAssignmentRead(
        id=assignment.id,
        restaurant_id=assignment.restaurant_id,
        table_id=assignment.table_id,
        table_name=table.name,
        staff_id=assignment.staff_id,
        staff_name=staff_name,
        assignment_date=assignment.assignment_date,
        service=cast(HostService, assignment.service),
        source=cast(AssignmentSource, assignment.source),
        created_at=assignment.created_at,
        updated_at=assignment.updated_at,
    )


def delete_assignment(
    db: Session,
    *,
    restaurant_id: str,
    table_id: str,
    assignment_date: date,
    service: HostService,
) -> None:
    assignment = (
        db.query(TableServerAssignment)
        .filter(
            TableServerAssignment.restaurant_id == restaurant_id,
            TableServerAssignment.table_id == table_id,
            TableServerAssignment.assignment_date == assignment_date,
            TableServerAssignment.service == service,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.delete(assignment)
    db.commit()
