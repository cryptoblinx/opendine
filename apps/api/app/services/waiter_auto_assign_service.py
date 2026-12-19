"""Split a service's tables among the waiters on the shift rota.

Runs only on request from the host board (no scheduler): when a manager opens
lunch or dinner on a day with no waiter on any table, or presses "Split again".
Claude proposes the split when an Anthropic key is configured; the fixed rule
takes over when it can't. Rows written here are marked "auto"; a manager's rows
("manual", for the service or for the whole day) are never touched and count as
fixed.
"""

from datetime import date, datetime, time, timedelta, timezone
from typing import cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import restaurant_today, restaurant_tz
from app.models.restaurant import Restaurant, RestaurantStaff
from app.models.staff_ops import StaffShift
from app.models.table import Table
from app.models.table_server_assignment import TableServerAssignment
from app.schemas.host_board import (
    AssignmentSource,
    AutoAssignResponse,
    AutoAssignService,
    HostBoardAssignmentRead,
    HostService,
)
from app.services.availability import get_open_ranges
from app.services.host_board_service import _filter_ranges_by_service
from app.services.waiter_split import SplitTable, split_by_rule
from app.services.waiter_split_ai import ask_claude_for_split

MIN_OVERLAP = timedelta(minutes=60)
SPLIT_ROLES = {"server"}
NOT_WORKING_SHIFT_STATUSES = {"cancelled", "no_show"}


def auto_assign_available(restaurant: Restaurant) -> bool:
    """Always on: without the AI the fixed rule does the split."""
    return True


def _service_window(
    restaurant: Restaurant, target_date: date, service: AutoAssignService
) -> tuple[datetime, datetime] | None:
    ranges = _filter_ranges_by_service(
        get_open_ranges(restaurant, target_date), service
    )
    if not ranges:
        return None
    tz = restaurant_tz(restaurant)
    midnight = datetime.combine(target_date, time(0, 0), tzinfo=tz)
    start = min(open_mins for open_mins, _ in ranges)
    end = max(close_mins for _, close_mins in ranges)
    return midnight + timedelta(minutes=start), midnight + timedelta(minutes=end)


def _as_aware(value: datetime) -> datetime:
    # SQLite hands back naive UTC; PostgreSQL hands back aware values.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _servers_in_window(
    db: Session, restaurant: Restaurant, window: tuple[datetime, datetime]
) -> list[str]:
    # Compare in UTC, the way shifts are stored (staff_ops_service._to_service_tz).
    start, end = (moment.astimezone(timezone.utc) for moment in window)
    shifts = (
        db.query(StaffShift)
        .join(RestaurantStaff, RestaurantStaff.id == StaffShift.staff_id)
        .filter(
            StaffShift.restaurant_id == restaurant.id,
            StaffShift.status.notin_(NOT_WORKING_SHIFT_STATUSES),
            StaffShift.scheduled_start_at < end,
            StaffShift.scheduled_end_at > start,
            RestaurantStaff.is_active.is_(True),
            RestaurantStaff.role.in_(SPLIT_ROLES),
        )
        .all()
    )
    on_shift = set()
    for shift in shifts:
        overlap = min(_as_aware(shift.scheduled_end_at), end) - max(
            _as_aware(shift.scheduled_start_at), start
        )
        if overlap >= MIN_OVERLAP:
            on_shift.add(shift.staff_id)
    return sorted(on_shift)


def servers_on_shift(
    db: Session, restaurant: Restaurant, target_date: date, service: AutoAssignService
) -> list[str]:
    """Active waiters whose shift overlaps the service by an hour or more."""
    window = _service_window(restaurant, target_date, service)
    if window is None:
        return []
    return _servers_in_window(db, restaurant, window)


def _rows_query(
    db: Session, restaurant_id: str, target_date: date, services: list[str]
):
    return (
        db.query(TableServerAssignment)
        .options(
            joinedload(TableServerAssignment.staff_member).joinedload(
                RestaurantStaff.user
            ),
            joinedload(TableServerAssignment.table),
        )
        .filter(
            TableServerAssignment.restaurant_id == restaurant_id,
            TableServerAssignment.assignment_date == target_date,
            TableServerAssignment.service.in_(services),
        )
    )


def _service_has_rows(
    db: Session, restaurant_id: str, target_date: date, service: AutoAssignService
) -> bool:
    return (
        _rows_query(db, restaurant_id, target_date, [service, "all"]).first()
        is not None
    )


def _read(row: TableServerAssignment) -> HostBoardAssignmentRead:
    staff = row.staff_member
    return HostBoardAssignmentRead(
        id=row.id,
        restaurant_id=row.restaurant_id,
        table_id=row.table_id,
        table_name=row.table.name if row.table else row.table_id,
        staff_id=row.staff_id,
        staff_name=staff.user.full_name if staff and staff.user else row.staff_id,
        assignment_date=row.assignment_date,
        service=cast(HostService, row.service),
        source=cast(AssignmentSource, row.source),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _service_rows(
    db: Session, restaurant_id: str, target_date: date, service: AutoAssignService
) -> list[HostBoardAssignmentRead]:
    db.expire_all()
    rows = _rows_query(db, restaurant_id, target_date, [service]).all()
    rows.sort(key=lambda r: (r.table.name if r.table else "", r.table_id))
    return [_read(r) for r in rows]


def _none(
    db: Session,
    restaurant_id: str,
    target_date: date,
    service: AutoAssignService,
    reason: str,
) -> AutoAssignResponse:
    return AutoAssignResponse(
        method="none",
        reason=reason,  # type: ignore[arg-type]
        assignments=_service_rows(db, restaurant_id, target_date, service),
    )


def _fixed_tables(
    db: Session, restaurant_id: str, target_date: date, service: AutoAssignService
) -> dict[str, str]:
    """Tables a manager set by hand, for this service or the whole day."""
    rows = (
        db.query(TableServerAssignment)
        .filter(
            TableServerAssignment.restaurant_id == restaurant_id,
            TableServerAssignment.assignment_date == target_date,
            TableServerAssignment.service.in_([service, "all"]),
            TableServerAssignment.source == "manual",
        )
        .order_by(TableServerAssignment.service.desc())
        .all()
    )
    fixed: dict[str, str] = {}
    for row in rows:
        # The service's own row wins over the whole-day one ("lunch"/"dinner"
        # sort after "all" descending), the same priority the board shows.
        fixed.setdefault(row.table_id, row.staff_id)
    return fixed


def _split_tables(db: Session, restaurant_id: str) -> list[SplitTable]:
    tables = (
        db.query(Table)
        .filter(Table.restaurant_id == restaurant_id, Table.is_active.is_(True))
        .all()
    )
    return [
        SplitTable(t.id, t.name, t.zone, t.pos_x, t.pos_y, t.max_capacity)
        for t in tables
    ]


def _insert_free_rows(
    db: Session,
    rid: str,
    target_date: date,
    service: AutoAssignService,
    split: dict[str, str],
) -> int:
    """Write the automatic rows one by one; a table someone filled meanwhile is kept.

    Each row has its own SAVEPOINT, so a manager's change made while Claude
    was thinking (or a second tab's split) loses the split only that one table.
    Sorted, so two splits at once lock tables in the same order.
    """
    written = 0
    for table_id, staff_id in sorted(split.items()):
        try:
            with db.begin_nested():
                db.add(
                    TableServerAssignment(
                        restaurant_id=rid,
                        table_id=table_id,
                        staff_id=staff_id,
                        assignment_date=target_date,
                        service=service,
                        source="auto",
                    )
                )
            written += 1
        except IntegrityError:
            continue
    return written


def _delete_auto_rows(
    db: Session, rid: str, target_date: date, service: AutoAssignService
) -> None:
    db.query(TableServerAssignment).filter(
        TableServerAssignment.restaurant_id == rid,
        TableServerAssignment.assignment_date == target_date,
        TableServerAssignment.service == service,
        TableServerAssignment.source == "auto",
    ).delete(synchronize_session=False)


def auto_assign(
    db: Session,
    restaurant: Restaurant,
    target_date: date,
    service: AutoAssignService,
    mode: str,
) -> AutoAssignResponse:
    rid = restaurant.id
    if target_date < restaurant_today(restaurant):
        # Viewing an old day must never rewrite who served it.
        return _none(db, rid, target_date, service, "past_date")

    window = _service_window(restaurant, target_date, service)
    if window is None:
        return _none(db, rid, target_date, service, "service_closed")

    if mode == "if_empty" and _service_has_rows(db, rid, target_date, service):
        return _none(db, rid, target_date, service, "already_assigned")

    server_ids = _servers_in_window(db, restaurant, window)
    if not server_ids:
        if mode == "redo":
            # Everyone's shift was cancelled: the automatic waiters go too.
            _delete_auto_rows(db, rid, target_date, service)
            db.commit()
        return _none(db, rid, target_date, service, "no_servers_on_shift")

    tables = _split_tables(db, rid)
    fixed = _fixed_tables(db, rid, target_date, service)
    split = ask_claude_for_split(tables, server_ids, fixed)
    method = "ai"
    if split is None:
        split = split_by_rule(tables, server_ids, fixed)
        method = "rule"

    # Only now, with the new split in hand, does a redo drop the old automatic rows,
    # in the same transaction as the new ones: a failure keeps the old split.
    if mode == "redo":
        _delete_auto_rows(db, rid, target_date, service)
    written = _insert_free_rows(db, rid, target_date, service, split)
    db.commit()

    if split and written == 0:
        return _none(db, rid, target_date, service, "already_assigned")
    return AutoAssignResponse(
        method=method,  # type: ignore[arg-type]
        reason=None,
        assignments=_service_rows(db, rid, target_date, service),
    )
