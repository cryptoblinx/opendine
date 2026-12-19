from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.core.limiter import limiter
from app.deps import (
    CurrentUser,
    DbSession,
    get_restaurant_staff_membership,
    require_restaurant_access,
    require_restaurant_management_access,
)
from app.models.restaurant import Restaurant
from app.schemas.staff_ops import (
    OvertimeUpdate,
    PinClockAction,
    StaffClockAction,
    StaffClockEventRead,
    StaffMemberCreate,
    StaffMemberRead,
    StaffMembershipRead,
    StaffMemberUpdate,
    StaffPinSet,
    StaffShiftCreate,
    StaffShiftRead,
    StaffShiftUpdate,
    TimesheetRead,
)
from app.services import staff_ops_service as svc

router = APIRouter(tags=["staff_ops"])


def _require_staff_self_or_management(
    restaurant_id: str,
    staff_id: str,
    current_user,
    db,
) -> None:
    """A worker acting on their own clock, or someone who runs the restaurant.

    It must not start with `require_restaurant_access`: that is the panel, and
    workers other than managers are not let into it, only into their own clock.
    """
    own = get_restaurant_staff_membership(
        restaurant_id, current_user.id, db, active_only=True
    )
    if own is not None and own.id == staff_id:
        return
    require_restaurant_management_access(restaurant_id, current_user, db)


@router.get("/staff/me/memberships", response_model=list[StaffMembershipRead])
def my_memberships(current_user: CurrentUser, db: DbSession):
    """Where the caller works, and in what role.

    /restaurants/me lists only the restaurants a user owns, so without this the
    web cannot tell a worker which restaurant they clock in at, or whether they
    manage it.
    """
    return svc.list_memberships_of_user(db, current_user.id)


@router.get("/restaurants/{restaurant_id}/staff", response_model=list[StaffMemberRead])
def list_staff(
    restaurant_id: str,
    include_inactive: bool = False,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.list_staff(db, restaurant_id, include_inactive=include_inactive)


@router.get("/restaurants/{restaurant_id}/staff/roles", response_model=list[str])
def list_staff_roles(restaurant_id: str, current_user: CurrentUser, db: DbSession):
    require_restaurant_access(restaurant_id, current_user, db)
    return sorted(svc.STAFF_ROLES)


@router.post(
    "/restaurants/{restaurant_id}/staff",
    response_model=StaffMemberRead,
    status_code=status.HTTP_201_CREATED,
)
def create_staff_member(
    restaurant_id: str,
    payload: StaffMemberCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.create_staff_member(db, restaurant_id, payload.model_dump())


@router.get(
    "/restaurants/{restaurant_id}/staff/{staff_id}", response_model=StaffMemberRead
)
def get_staff_member(
    restaurant_id: str, staff_id: str, current_user: CurrentUser, db: DbSession
):
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.get_staff_member(db, restaurant_id, staff_id)


@router.patch(
    "/restaurants/{restaurant_id}/staff/{staff_id}", response_model=StaffMemberRead
)
def update_staff_member(
    restaurant_id: str,
    staff_id: str,
    payload: StaffMemberUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.update_staff_member(
        db, restaurant_id, staff_id, payload.model_dump(exclude_unset=True)
    )


@router.delete(
    "/restaurants/{restaurant_id}/staff/{staff_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def deactivate_staff_member(
    restaurant_id: str, staff_id: str, current_user: CurrentUser, db: DbSession
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    svc.deactivate_staff_member(db, restaurant_id, staff_id)


@router.get(
    "/restaurants/{restaurant_id}/shifts",
    response_model=list[StaffShiftRead],
)
def list_shifts(
    restaurant_id: str,
    from_at: datetime | None = Query(None, alias="from"),
    to_at: datetime | None = Query(None, alias="to"),
    staff_id: str | None = None,
    status_filter: str | None = Query(None, alias="status"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.list_shifts(
        db,
        restaurant_id,
        from_at=from_at,
        to_at=to_at,
        staff_id=staff_id,
        status_filter=status_filter,
    )


@router.post(
    "/restaurants/{restaurant_id}/shifts",
    response_model=StaffShiftRead,
    status_code=status.HTTP_201_CREATED,
)
def create_shift(
    restaurant_id: str,
    payload: StaffShiftCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.create_shift(
        db,
        restaurant_id,
        payload.model_dump(),
        created_by_user_id=current_user.id,
    )


@router.patch(
    "/restaurants/{restaurant_id}/shifts/{shift_id}",
    response_model=StaffShiftRead,
)
def update_shift(
    restaurant_id: str,
    shift_id: str,
    payload: StaffShiftUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.update_shift(
        db, restaurant_id, shift_id, payload.model_dump(exclude_unset=True)
    )


@router.delete(
    "/restaurants/{restaurant_id}/shifts/{shift_id}",
    response_model=StaffShiftRead,
)
def cancel_shift(
    restaurant_id: str,
    shift_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.cancel_shift(db, restaurant_id, shift_id)


@router.get(
    "/restaurants/{restaurant_id}/shifts/active",
    response_model=list[StaffShiftRead],
)
def list_active_shifts(restaurant_id: str, current_user: CurrentUser, db: DbSession):
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.list_active_shifts(db, restaurant_id)


@router.post(
    "/restaurants/{restaurant_id}/staff/me/clock-in",
    response_model=StaffShiftRead,
)
def clock_in_me(
    restaurant_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    membership = get_restaurant_staff_membership(
        restaurant_id, current_user.id, db, active_only=True
    )
    if not membership:
        raise HTTPException(
            status_code=403, detail="No active staff membership for this restaurant"
        )
    return svc.clock_in(
        db,
        restaurant_id,
        membership.id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/me/clock-out",
    response_model=StaffShiftRead,
)
def clock_out_me(
    restaurant_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    membership = get_restaurant_staff_membership(
        restaurant_id, current_user.id, db, active_only=True
    )
    if not membership:
        raise HTTPException(
            status_code=403, detail="No active staff membership for this restaurant"
        )
    return svc.clock_out(
        db,
        restaurant_id,
        membership.id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.get(
    "/restaurants/{restaurant_id}/staff/me/timesheet",
    response_model=TimesheetRead,
)
def my_timesheet(
    restaurant_id: str,
    from_at: datetime | None = Query(None, alias="from"),
    to_at: datetime | None = Query(None, alias="to"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    membership = get_restaurant_staff_membership(
        restaurant_id, current_user.id, db, active_only=True
    )
    if not membership:
        raise HTTPException(
            status_code=403, detail="Not a staff member of this restaurant"
        )
    return svc.get_my_timesheet(
        db,
        restaurant_id,
        membership.id,
        from_at=from_at,
        to_at=to_at,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
    response_model=StaffShiftRead,
)
def clock_in(
    restaurant_id: str,
    staff_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    _require_staff_self_or_management(restaurant_id, staff_id, current_user, db)
    return svc.clock_in(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
    response_model=StaffShiftRead,
)
def clock_out(
    restaurant_id: str,
    staff_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    _require_staff_self_or_management(restaurant_id, staff_id, current_user, db)
    return svc.clock_out(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/break-start",
    response_model=StaffShiftRead,
)
def break_start(
    restaurant_id: str,
    staff_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    _require_staff_self_or_management(restaurant_id, staff_id, current_user, db)
    return svc.break_start(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/break-end",
    response_model=StaffShiftRead,
)
def break_end(
    restaurant_id: str,
    staff_id: str,
    payload: StaffClockAction,
    current_user: CurrentUser,
    db: DbSession,
):
    _require_staff_self_or_management(restaurant_id, staff_id, current_user, db)
    return svc.break_end(
        db,
        restaurant_id,
        staff_id,
        actor_user_id=current_user.id,
        note=payload.note,
        source=payload.source,
    )


@router.get(
    "/restaurants/{restaurant_id}/staff/{staff_id}/clock-events",
    response_model=list[StaffClockEventRead],
)
def list_clock_events(
    restaurant_id: str,
    staff_id: str,
    from_at: datetime | None = Query(None, alias="from"),
    to_at: datetime | None = Query(None, alias="to"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    _require_staff_self_or_management(restaurant_id, staff_id, current_user, db)
    return svc.list_clock_events(
        db,
        restaurant_id,
        staff_id,
        from_at=from_at,
        to_at=to_at,
    )


@router.patch(
    "/restaurants/{restaurant_id}/shifts/{shift_id}/overtime",
    response_model=StaffShiftRead,
)
def update_overtime(
    restaurant_id: str,
    shift_id: str,
    payload: OvertimeUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.record_overtime(
        db,
        restaurant_id,
        shift_id,
        overtime_minutes=payload.overtime_minutes,
        overtime_type=payload.overtime_type,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/pin",
    status_code=status.HTTP_204_NO_CONTENT,
)
def set_staff_pin(
    restaurant_id: str,
    staff_id: str,
    payload: StaffPinSet,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    svc.set_staff_pin(db, restaurant_id, staff_id, payload.pin)


def _staff_pin_key(request: Request) -> str:
    """The worker whose PIN is being tried, whatever address the try comes from."""
    return f"staff-pin:{request.path_params['staff_id']}"


# Clock-in and clock-out by PIN need no login, only a worker's four-digit PIN,
# and both check it before anything else. So their limit counts the worker, not
# the address: per address, someone with many addresses would get five more
# tries at one PIN from each. One shared scope, because slowapi otherwise scopes
# a limit by the request's path, and in and out would count apart: five tries a
# minute per worker in all. A colleague at the same terminal is not slowed down.
# The cost: whoever knows a worker's staff id can spend that worker's tries.
# tests/test_client_ip_behind_proxy.py pins this.
staff_pin_limit = limiter.shared_limit(
    "5/minute", scope="staff-pin", key_func=_staff_pin_key
)


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/clock-in-pin",
    response_model=StaffShiftRead,
)
@staff_pin_limit
def clock_in_pin(
    request: Request,
    restaurant_id: str,
    staff_id: str,
    payload: PinClockAction,
    db: DbSession,
):
    """Terminal clock-in: no JWT required — verified by 4-digit staff PIN."""
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return svc.clock_in_with_pin(
        db,
        restaurant_id,
        staff_id,
        payload.pin,
        note=payload.note,
        source=payload.source,
    )


@router.post(
    "/restaurants/{restaurant_id}/staff/{staff_id}/clock-out-pin",
    response_model=StaffShiftRead,
)
@staff_pin_limit
def clock_out_pin(
    request: Request,
    restaurant_id: str,
    staff_id: str,
    payload: PinClockAction,
    db: DbSession,
):
    """Terminal clock-out: no JWT required — verified by 4-digit staff PIN."""
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return svc.clock_out_with_pin(
        db,
        restaurant_id,
        staff_id,
        payload.pin,
        note=payload.note,
        source=payload.source,
    )
