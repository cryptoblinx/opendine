import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.phone import is_reserved_email
from app.core.timezone import DEFAULT_TZ, default_now
from app.core.security import hash_password, verify_password
from app.models.restaurant import Restaurant, RestaurantStaff
from app.models.staff_ops import StaffClockEvent, StaffShift
from app.models.user import User

STAFF_ROLES = {"manager", "host", "server", "runner", "staff"}
SHIFT_STATUSES = {"scheduled", "in_progress", "completed", "cancelled", "no_show"}
CLOCK_EVENT_TYPES = {"clock_in", "clock_out", "break_start", "break_end"}


def _to_service_tz(value: datetime) -> datetime:
    """
    Normalize to timezone-aware UTC while interpreting naive values as the default service timezone.
    """
    if value.tzinfo is None:
        value = value.replace(tzinfo=DEFAULT_TZ)
    return value.astimezone(timezone.utc)


def _to_utc_from_db(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_staff_query(db: Session, restaurant_id: str):
    return (
        db.query(RestaurantStaff)
        .options(selectinload(RestaurantStaff.user))
        .filter(RestaurantStaff.restaurant_id == restaurant_id)
    )


def list_memberships_of_user(db: Session, user_id: str) -> list[dict[str, str]]:
    """The user's active staff memberships at active restaurants, by restaurant name."""
    rows = (
        db.query(RestaurantStaff, Restaurant.name)
        .join(Restaurant, Restaurant.id == RestaurantStaff.restaurant_id)
        .filter(
            RestaurantStaff.user_id == user_id,
            RestaurantStaff.is_active.is_(True),
            Restaurant.is_active.is_(True),
        )
        .order_by(Restaurant.name, RestaurantStaff.id)
        .all()
    )
    return [
        {
            "staff_id": staff.id,
            "restaurant_id": staff.restaurant_id,
            "restaurant_name": name,
            "role": staff.role,
        }
        for staff, name in rows
    ]


def list_staff(
    db: Session, restaurant_id: str, include_inactive: bool = False
) -> list[RestaurantStaff]:
    q = _get_staff_query(db, restaurant_id)
    if not include_inactive:
        q = q.filter(RestaurantStaff.is_active.is_(True))
    return q.order_by(RestaurantStaff.created_at, RestaurantStaff.id).all()


def get_staff_member(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    include_inactive: bool = True,
) -> RestaurantStaff:
    q = _get_staff_query(db, restaurant_id).filter(RestaurantStaff.id == staff_id)
    if not include_inactive:
        q = q.filter(RestaurantStaff.is_active.is_(True))
    staff = q.first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found")
    return staff


def _ensure_valid_staff_role(role: str) -> None:
    if role not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid staff role. Allowed: {', '.join(sorted(STAFF_ROLES))}",
        )


def _ensure_not_last_manager(
    db: Session,
    restaurant_id: str,
    staff: RestaurantStaff,
    next_role: str,
    next_is_active: bool,
) -> None:
    if staff.role != "manager" or not staff.is_active:
        return
    if next_role == "manager" and next_is_active:
        return

    remaining_active_managers = (
        db.query(RestaurantStaff)
        .filter(
            RestaurantStaff.restaurant_id == restaurant_id,
            RestaurantStaff.id != staff.id,
            RestaurantStaff.role == "manager",
            RestaurantStaff.is_active.is_(True),
        )
        .count()
    )
    if remaining_active_managers == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one active manager is required",
        )


CANNOT_ADD_THIS_EMAIL = "This email cannot be added to the team. Use another one."
KEEPS_ITS_OWN_DETAILS = f"This person manages their own name and phone from their {settings.APP_NAME} account."


def _clean_phone(phone: str | None) -> str | None:
    return (phone or "").strip() or None


def _changed_details(user: User, data: dict[str, Any]) -> dict[str, str | None]:
    """The name and phone the edit form really changes. The web form sends both
    back on every save, the phone as "" when there is none, so both sides are
    compared without surrounding spaces."""
    changed: dict[str, str | None] = {}
    if data.get("full_name") is not None:
        full_name = str(data["full_name"]).strip()
        if full_name != (user.full_name or "").strip():
            changed["full_name"] = full_name
    if "phone" in data:
        phone = _clean_phone(data["phone"])
        if phone != _clean_phone(user.phone):
            changed["phone"] = phone
    return changed


# The staff form writes a new account and its job in the same request.
MADE_WITH_THE_JOB = timedelta(minutes=10)


def _as_utc(moment: datetime) -> datetime:
    # SQLite hands datetimes back without a zone; they were stored in UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _account_is_the_restaurants(
    db: Session, restaurant_id: str, staff: RestaurantStaff
) -> bool:
    """An account this restaurant's staff form made, staff-only and working for
    this restaurant alone: the restaurant keeps its name and phone up to date.
    Any other account is its owner's own: a diner, an owner or admin, someone
    another restaurant also employs, or one the old form linked after its owner
    had made it (made long before the job)."""
    user = staff.user
    if user.role != "restaurant_staff":
        return False
    if _as_utc(staff.created_at) - _as_utc(user.created_at) > MADE_WITH_THE_JOB:
        return False
    elsewhere = (
        db.query(RestaurantStaff.id)
        .filter(
            RestaurantStaff.user_id == user.id,
            RestaurantStaff.restaurant_id != restaurant_id,
        )
        .first()
    )
    return elsewhere is None


def create_staff_member(
    db: Session, restaurant_id: str, data: dict[str, Any]
) -> RestaurantStaff:
    role = data.get("role", "staff")
    _ensure_valid_staff_role(role)

    email = str(data["email"]).lower().strip()
    if is_reserved_email(email):
        # A reserved placeholder address: same answer as any refused email.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=CANNOT_ADD_THIS_EMAIL
        )
    full_name = data["full_name"].strip()
    phone = _clean_phone(data.get("phone"))

    # Capitals ignored: /auth/register keeps them before the @, so "Ana@" and
    # "ana@" can be two accounts. The one on this team, if any, is the one meant.
    matches = db.query(User).filter(func.lower(User.email) == email).all()
    user = None
    membership = None
    if matches:
        membership = (
            db.query(RestaurantStaff)
            .filter(
                RestaurantStaff.restaurant_id == restaurant_id,
                RestaurantStaff.user_id.in_([match.id for match in matches]),
            )
            .first()
        )
        user = membership.user if membership else matches[0]
        # An account this team never had is someone's own: the staff form makes
        # new accounts only ("new email only"). Adding one
        # back to this team changes the membership, never the account, and a
        # switched-off login stays off. The answer says nothing about the account.
        if membership is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=CANNOT_ADD_THIS_EMAIL
            )
    else:
        user = User(
            email=email,
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            full_name=full_name,
            phone=phone,
            role="restaurant_staff",
            preferred_language="en",
        )
        # Another restaurant can add the same new email at the same instant; its
        # account, saved first, now has the email. The same answer as a second
        # later, and a SAVEPOINT so only this insert is undone.
        try:
            with db.begin_nested():
                db.add(user)
        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail=CANNOT_ADD_THIS_EMAIL
            ) from None

    if membership:
        membership.role = role
        membership.is_active = True
        membership.updated_at = _utc_now()
    else:
        membership = RestaurantStaff(
            restaurant_id=restaurant_id,
            user_id=user.id,
            role=role,
            is_active=True,
        )
        db.add(membership)

    db.commit()
    return get_staff_member(db, restaurant_id, membership.id)


def update_staff_member(
    db: Session, restaurant_id: str, staff_id: str, data: dict[str, Any]
) -> RestaurantStaff:
    staff = get_staff_member(db, restaurant_id, staff_id)
    next_role = data.get("role", staff.role)
    next_is_active = data.get("is_active", staff.is_active)
    _ensure_valid_staff_role(next_role)
    _ensure_not_last_manager(db, restaurant_id, staff, next_role, next_is_active)

    # Checked before anything changes, so a refused rename changes nothing.
    details = _changed_details(staff.user, data)
    if details and not _account_is_the_restaurants(db, restaurant_id, staff):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=KEEPS_ITS_OWN_DETAILS
        )

    if "role" in data and data["role"] is not None:
        staff.role = next_role
    if "is_active" in data and data["is_active"] is not None:
        staff.is_active = next_is_active
    staff.updated_at = _utc_now()

    for field, value in details.items():
        setattr(staff.user, field, value)
    # No role change here: the staff form makes restaurant_staff accounts itself,
    # and turning someone's own account into staff would make it renamable.

    db.commit()
    return get_staff_member(db, restaurant_id, staff.id)


def deactivate_staff_member(db: Session, restaurant_id: str, staff_id: str) -> None:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    _ensure_not_last_manager(db, restaurant_id, staff, staff.role, False)
    staff.is_active = False
    staff.updated_at = _utc_now()
    db.commit()


PIN_MAX_TRIES = 5
PIN_LOCK_MINUTES = 15


def _check_pin(db: Session, staff: RestaurantStaff, pin: str) -> None:
    """Refuse a wrong PIN; lock it after PIN_MAX_TRIES wrong tries in a row.

    A 4-digit PIN fell to guessing in about 17 hours at 5 tries a minute. While
    locked even the right PIN is refused; a manager unlocks it by setting a new
    one (set_staff_pin), or it unlocks by itself after PIN_LOCK_MINUTES.
    """
    if not staff.pin_hash:
        raise HTTPException(
            status_code=400, detail="PIN not configured for this staff member"
        )
    now = _utc_now()
    locked_until = _to_utc_from_db(staff.pin_locked_until)
    if locked_until and locked_until > now:
        raise HTTPException(
            status_code=429,
            detail="PIN locked after too many wrong tries. Ask a manager or wait.",
        )
    if not verify_password(pin, staff.pin_hash):
        staff.pin_failed_attempts = (staff.pin_failed_attempts or 0) + 1
        if staff.pin_failed_attempts >= PIN_MAX_TRIES:
            staff.pin_locked_until = now + timedelta(minutes=PIN_LOCK_MINUTES)
            staff.pin_failed_attempts = 0
        db.commit()  # the count must survive the error below
        raise HTTPException(status_code=401, detail="Invalid PIN")
    staff.pin_failed_attempts = 0
    staff.pin_locked_until = None


def set_staff_pin(db: Session, restaurant_id: str, staff_id: str, pin: str) -> None:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    staff.pin_hash = hash_password(pin)
    staff.pin_failed_attempts = 0
    staff.pin_locked_until = None
    staff.updated_at = _utc_now()
    db.commit()


def clock_in_with_pin(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    pin: str,
    *,
    note: str | None = None,
    source: str = "terminal",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    _check_pin(db, staff, pin)
    return clock_in(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=staff.user_id,
        note=note,
        source=source,
    )


def clock_out_with_pin(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    pin: str,
    *,
    note: str | None = None,
    source: str = "terminal",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    _check_pin(db, staff, pin)
    return clock_out(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=staff.user_id,
        note=note,
        source=source,
    )


def _validate_shift_window(
    start_at: datetime, end_at: datetime
) -> tuple[datetime, datetime]:
    start_at = _to_service_tz(start_at)
    end_at = _to_service_tz(end_at)
    if end_at <= start_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="scheduled_end_at must be after scheduled_start_at",
        )
    return start_at, end_at


def _ensure_shift_no_overlap(
    db: Session,
    staff_id: str,
    start_at: datetime,
    end_at: datetime,
    *,
    exclude_shift_id: str | None = None,
) -> None:
    q = db.query(StaffShift).filter(
        StaffShift.staff_id == staff_id,
        StaffShift.status != "cancelled",
        StaffShift.scheduled_start_at < end_at,
        StaffShift.scheduled_end_at > start_at,
    )
    if exclude_shift_id:
        q = q.filter(StaffShift.id != exclude_shift_id)
    conflict = q.first()
    if conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Shift overlaps with an existing shift",
        )


def get_shift(db: Session, restaurant_id: str, shift_id: str) -> StaffShift:
    shift = (
        db.query(StaffShift)
        .options(
            selectinload(StaffShift.staff_member).selectinload(RestaurantStaff.user)
        )
        .filter(StaffShift.id == shift_id, StaffShift.restaurant_id == restaurant_id)
        .first()
    )
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    return shift


def list_shifts(
    db: Session,
    restaurant_id: str,
    *,
    from_at: datetime | None = None,
    to_at: datetime | None = None,
    staff_id: str | None = None,
    status_filter: str | None = None,
) -> list[StaffShift]:
    q = (
        db.query(StaffShift)
        .options(
            selectinload(StaffShift.staff_member).selectinload(RestaurantStaff.user)
        )
        .filter(StaffShift.restaurant_id == restaurant_id)
    )
    if from_at:
        q = q.filter(StaffShift.scheduled_end_at >= _to_service_tz(from_at))
    if to_at:
        q = q.filter(StaffShift.scheduled_start_at <= _to_service_tz(to_at))
    if staff_id:
        q = q.filter(StaffShift.staff_id == staff_id)
    if status_filter:
        q = q.filter(StaffShift.status == status_filter)
    return q.order_by(StaffShift.scheduled_start_at, StaffShift.id).all()


def create_shift(
    db: Session,
    restaurant_id: str,
    data: dict[str, Any],
    *,
    created_by_user_id: str,
) -> StaffShift:
    staff = get_staff_member(
        db, restaurant_id, data["staff_id"], include_inactive=False
    )
    start_at, end_at = _validate_shift_window(
        data["scheduled_start_at"], data["scheduled_end_at"]
    )
    _ensure_shift_no_overlap(db, staff.id, start_at, end_at)

    shift = StaffShift(
        restaurant_id=restaurant_id,
        staff_id=staff.id,
        scheduled_start_at=start_at,
        scheduled_end_at=end_at,
        notes=data.get("notes"),
        status="scheduled",
        created_by_user_id=created_by_user_id,
    )
    db.add(shift)
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def update_shift(
    db: Session, restaurant_id: str, shift_id: str, data: dict[str, Any]
) -> StaffShift:
    shift = get_shift(db, restaurant_id, shift_id)
    next_start = (
        _to_service_tz(data["scheduled_start_at"])
        if data.get("scheduled_start_at") is not None
        else _to_utc_from_db(shift.scheduled_start_at)
    )
    next_end = (
        _to_service_tz(data["scheduled_end_at"])
        if data.get("scheduled_end_at") is not None
        else _to_utc_from_db(shift.scheduled_end_at)
    )
    if next_start is None or next_end is None:
        raise HTTPException(status_code=400, detail="Shift schedule is invalid")
    if next_end <= next_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="scheduled_end_at must be after scheduled_start_at",
        )
    _ensure_shift_no_overlap(
        db, shift.staff_id, next_start, next_end, exclude_shift_id=shift.id
    )

    if "status" in data and data["status"] is not None:
        next_status = data["status"]
        if next_status not in SHIFT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid shift status")
        shift.status = next_status

    shift.scheduled_start_at = next_start
    shift.scheduled_end_at = next_end
    if "notes" in data:
        shift.notes = data["notes"]
    shift.updated_at = _utc_now()

    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def cancel_shift(db: Session, restaurant_id: str, shift_id: str) -> StaffShift:
    shift = get_shift(db, restaurant_id, shift_id)
    if shift.status == "in_progress":
        raise HTTPException(status_code=400, detail="Cannot cancel a shift in progress")
    shift.status = "cancelled"
    shift.updated_at = _utc_now()
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def record_overtime(
    db: Session,
    restaurant_id: str,
    shift_id: str,
    overtime_minutes: int,
    overtime_type: str,
) -> StaffShift:
    if overtime_type not in {"pay", "time_off"}:
        raise HTTPException(
            status_code=400, detail="overtime_type must be 'pay' or 'time_off'"
        )
    shift = get_shift(db, restaurant_id, shift_id)
    shift.overtime_minutes = overtime_minutes
    shift.overtime_type = overtime_type
    shift.updated_at = _utc_now()
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def list_active_shifts(db: Session, restaurant_id: str) -> list[StaffShift]:
    return (
        db.query(StaffShift)
        .options(
            selectinload(StaffShift.staff_member).selectinload(RestaurantStaff.user)
        )
        .filter(
            StaffShift.restaurant_id == restaurant_id,
            StaffShift.status == "in_progress",
            StaffShift.actual_clock_out_at.is_(None),
        )
        .order_by(StaffShift.actual_clock_in_at, StaffShift.id)
        .all()
    )


def _find_open_shift(db: Session, staff_id: str) -> StaffShift | None:
    return (
        db.query(StaffShift)
        .filter(
            StaffShift.staff_id == staff_id,
            StaffShift.status == "in_progress",
            StaffShift.actual_clock_out_at.is_(None),
        )
        .order_by(StaffShift.actual_clock_in_at.desc(), StaffShift.id.desc())
        .first()
    )


def _find_scheduled_shift_for_clock_in(
    db: Session, staff_id: str, when_at: datetime
) -> StaffShift | None:
    search_start = when_at - timedelta(hours=6)
    search_end = when_at + timedelta(hours=6)
    candidates = (
        db.query(StaffShift)
        .filter(
            StaffShift.staff_id == staff_id,
            StaffShift.status == "scheduled",
            StaffShift.scheduled_start_at <= search_end,
            StaffShift.scheduled_end_at >= search_start,
        )
        .all()
    )
    if not candidates:
        return None

    return min(
        candidates,
        key=lambda s: abs(
            (
                (_to_utc_from_db(s.scheduled_start_at) or when_at) - when_at
            ).total_seconds()
        ),
    )


def _create_clock_event(
    db: Session,
    *,
    restaurant_id: str,
    staff_id: str,
    shift_id: str | None,
    event_type: str,
    occurred_at: datetime,
    actor_user_id: str,
    source: str,
    note: str | None,
) -> StaffClockEvent:
    if event_type not in CLOCK_EVENT_TYPES:
        raise HTTPException(status_code=400, detail="Invalid clock event type")
    event = StaffClockEvent(
        restaurant_id=restaurant_id,
        staff_id=staff_id,
        shift_id=shift_id,
        event_type=event_type,
        occurred_at=occurred_at,
        actor_user_id=actor_user_id,
        source=source,
        note=note,
    )
    db.add(event)
    return event


def clock_in(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    actor_user_id: str,
    note: str | None = None,
    source: str = "dashboard",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    when_at = default_now().astimezone(timezone.utc)

    open_shift = _find_open_shift(db, staff.id)
    if open_shift:
        raise HTTPException(
            status_code=409, detail="Staff member is already clocked in"
        )

    shift = _find_scheduled_shift_for_clock_in(db, staff.id, when_at)
    if shift is None:
        shift = StaffShift(
            restaurant_id=restaurant_id,
            staff_id=staff.id,
            scheduled_start_at=when_at,
            scheduled_end_at=when_at + timedelta(hours=4),
            actual_clock_in_at=when_at,
            status="in_progress",
            notes=note,
            created_by_user_id=actor_user_id,
        )
        db.add(shift)
        db.flush()
    else:
        shift.actual_clock_in_at = when_at
        shift.status = "in_progress"
        shift.updated_at = _utc_now()

    _create_clock_event(
        db,
        restaurant_id=restaurant_id,
        staff_id=staff.id,
        shift_id=shift.id,
        event_type="clock_in",
        occurred_at=when_at,
        actor_user_id=actor_user_id,
        source=source,
        note=note,
    )
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def clock_out(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    actor_user_id: str,
    note: str | None = None,
    source: str = "dashboard",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    when_at = default_now().astimezone(timezone.utc)

    shift = _find_open_shift(db, staff.id)
    if not shift:
        raise HTTPException(status_code=409, detail="No active shift to clock out")

    actual_clock_in_at = _to_utc_from_db(shift.actual_clock_in_at)
    if actual_clock_in_at and when_at < actual_clock_in_at:
        raise HTTPException(
            status_code=400,
            detail="Clock out time cannot be before clock in time",
        )

    shift.actual_clock_out_at = when_at
    shift.status = "completed"
    shift.updated_at = _utc_now()

    _create_clock_event(
        db,
        restaurant_id=restaurant_id,
        staff_id=staff.id,
        shift_id=shift.id,
        event_type="clock_out",
        occurred_at=when_at,
        actor_user_id=actor_user_id,
        source=source,
        note=note,
    )
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def break_start(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    actor_user_id: str,
    note: str | None = None,
    source: str = "dashboard",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    when_at = default_now().astimezone(timezone.utc)

    shift = _find_open_shift(db, staff.id)
    if not shift:
        raise HTTPException(status_code=409, detail="No active shift to start a break")

    last_break_start = (
        db.query(StaffClockEvent)
        .filter(
            StaffClockEvent.staff_id == staff.id,
            StaffClockEvent.shift_id == shift.id,
            StaffClockEvent.event_type == "break_start",
        )
        .order_by(StaffClockEvent.occurred_at.desc())
        .first()
    )
    last_break_end = (
        db.query(StaffClockEvent)
        .filter(
            StaffClockEvent.staff_id == staff.id,
            StaffClockEvent.shift_id == shift.id,
            StaffClockEvent.event_type == "break_end",
        )
        .order_by(StaffClockEvent.occurred_at.desc())
        .first()
    )
    if last_break_start and (
        not last_break_end
        or _to_utc_from_db(last_break_end.occurred_at)
        < _to_utc_from_db(last_break_start.occurred_at)
    ):
        raise HTTPException(status_code=409, detail="A break is already in progress")

    _create_clock_event(
        db,
        restaurant_id=restaurant_id,
        staff_id=staff.id,
        shift_id=shift.id,
        event_type="break_start",
        occurred_at=when_at,
        actor_user_id=actor_user_id,
        source=source,
        note=note,
    )
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def break_end(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    actor_user_id: str,
    note: str | None = None,
    source: str = "dashboard",
) -> StaffShift:
    staff = get_staff_member(db, restaurant_id, staff_id, include_inactive=False)
    when_at = default_now().astimezone(timezone.utc)

    shift = _find_open_shift(db, staff.id)
    if not shift:
        raise HTTPException(status_code=409, detail="No active shift to end a break")

    last_break_start = (
        db.query(StaffClockEvent)
        .filter(
            StaffClockEvent.staff_id == staff.id,
            StaffClockEvent.shift_id == shift.id,
            StaffClockEvent.event_type == "break_start",
        )
        .order_by(StaffClockEvent.occurred_at.desc())
        .first()
    )
    last_break_end = (
        db.query(StaffClockEvent)
        .filter(
            StaffClockEvent.staff_id == staff.id,
            StaffClockEvent.shift_id == shift.id,
            StaffClockEvent.event_type == "break_end",
        )
        .order_by(StaffClockEvent.occurred_at.desc())
        .first()
    )
    if not last_break_start or (
        last_break_end
        and _to_utc_from_db(last_break_end.occurred_at)
        >= _to_utc_from_db(last_break_start.occurred_at)
    ):
        raise HTTPException(status_code=409, detail="No open break to end")

    break_duration_minutes = int(
        (when_at - _to_utc_from_db(last_break_start.occurred_at)).total_seconds() / 60
    )
    shift.break_minutes = (shift.break_minutes or 0) + max(0, break_duration_minutes)
    shift.updated_at = _utc_now()

    _create_clock_event(
        db,
        restaurant_id=restaurant_id,
        staff_id=staff.id,
        shift_id=shift.id,
        event_type="break_end",
        occurred_at=when_at,
        actor_user_id=actor_user_id,
        source=source,
        note=note,
    )
    db.commit()
    return get_shift(db, restaurant_id, shift.id)


def list_clock_events(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    from_at: datetime | None = None,
    to_at: datetime | None = None,
) -> list[StaffClockEvent]:
    q = db.query(StaffClockEvent).filter(
        StaffClockEvent.restaurant_id == restaurant_id,
        StaffClockEvent.staff_id == staff_id,
    )
    if from_at:
        q = q.filter(StaffClockEvent.occurred_at >= _to_service_tz(from_at))
    if to_at:
        q = q.filter(StaffClockEvent.occurred_at <= _to_service_tz(to_at))
    return q.order_by(
        StaffClockEvent.occurred_at.desc(), StaffClockEvent.id.desc()
    ).all()


def get_my_timesheet(
    db: Session,
    restaurant_id: str,
    staff_id: str,
    *,
    from_at: datetime | None = None,
    to_at: datetime | None = None,
) -> dict:
    q = (
        db.query(StaffShift)
        .options(
            selectinload(StaffShift.staff_member).selectinload(RestaurantStaff.user)
        )
        .filter(
            StaffShift.restaurant_id == restaurant_id,
            StaffShift.staff_id == staff_id,
            StaffShift.status.in_(["completed", "in_progress"]),
        )
    )
    if from_at:
        q = q.filter(StaffShift.scheduled_end_at >= _to_service_tz(from_at))
    if to_at:
        q = q.filter(StaffShift.scheduled_start_at <= _to_service_tz(to_at))
    shifts = q.order_by(StaffShift.scheduled_start_at.desc()).all()

    total_worked = 0
    total_break = 0
    total_overtime = 0
    for s in shifts:
        if s.actual_clock_in_at and s.actual_clock_out_at:
            ci = _to_utc_from_db(s.actual_clock_in_at)
            co = _to_utc_from_db(s.actual_clock_out_at)
            if ci and co:
                total_worked += int((co - ci).total_seconds() / 60)
        total_break += s.break_minutes or 0
        total_overtime += s.overtime_minutes or 0

    return {
        "shifts": shifts,
        "total_worked_minutes": total_worked,
        "total_break_minutes": total_break,
        "total_overtime_minutes": total_overtime,
    }
