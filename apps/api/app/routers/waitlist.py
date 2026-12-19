import logging

from fastapi import APIRouter, HTTPException, status

from app.deps import CurrentUser, DbSession, require_restaurant_access
from app.models.restaurant import Restaurant
from app.models.waitlist import WaitlistEntry
from app.schemas.reservation import ReservationCreate, ReservationRead
from app.schemas.waitlist import WaitlistCreate, WaitlistRead, WaitlistUpdate
from app.services.reservation import create_reservation as svc_create

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/waitlist", tags=["waitlist"])


@router.post("", response_model=WaitlistRead, status_code=status.HTTP_201_CREATED)
def join_waitlist(payload: WaitlistCreate, current_user: CurrentUser, db: DbSession):
    entry = WaitlistEntry(user_id=current_user.id, **payload.model_dump())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


@router.get("/me", response_model=list[WaitlistRead])
def my_waitlist(current_user: CurrentUser, db: DbSession):
    return (
        db.query(WaitlistEntry)
        .filter(WaitlistEntry.user_id == current_user.id)
        .order_by(WaitlistEntry.requested_date.desc())
        .all()
    )


@router.get("/restaurant/{restaurant_id}", response_model=list[WaitlistRead])
def restaurant_waitlist(
    restaurant_id: str,
    active_only: bool = False,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)

    q = db.query(WaitlistEntry).filter(WaitlistEntry.restaurant_id == restaurant_id)
    if active_only:
        q = q.filter(WaitlistEntry.status.in_(["waiting", "notified"]))

    return q.order_by(
        WaitlistEntry.requested_date.desc(),
        WaitlistEntry.requested_time.desc(),
        WaitlistEntry.created_at.desc(),
    ).all()


@router.patch("/{entry_id}", response_model=WaitlistRead)
def update_waitlist_entry(
    entry_id: str,
    payload: WaitlistUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    entry = db.get(WaitlistEntry, entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Waitlist entry not found")

    if current_user.role == "diner":
        if entry.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        if payload.status and payload.status != "cancelled":
            raise HTTPException(
                status_code=403, detail="Diners can only cancel waitlist entries"
            )
    else:
        require_restaurant_access(entry.restaurant_id, current_user, db)

    previous_status = entry.status
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(entry, field, value)
    db.commit()
    db.refresh(entry)

    # When staff marks an entry as notified, trigger waitlist-available messaging.
    if previous_status != "notified" and entry.status == "notified":
        restaurant = db.get(Restaurant, entry.restaurant_id)
        restaurant_name = restaurant.name if restaurant else ""
        try:
            from app.services.notification_service import send_waitlist_notification

            send_waitlist_notification(db, entry, restaurant_name, restaurant)
        except Exception:
            logger.exception(
                "Waitlist notification failed waitlist_entry_id=%s", entry.id
            )

    return entry


@router.post(
    "/{entry_id}/convert",
    response_model=ReservationRead,
    status_code=status.HTTP_201_CREATED,
)
def convert_to_reservation(entry_id: str, current_user: CurrentUser, db: DbSession):
    """
    Convert a waitlist entry into a confirmed reservation.
    """
    # Locked until the commit below: a double click or a second tablet waits,
    # then finds the entry already confirmed instead of booking it again.
    entry = db.get(WaitlistEntry, entry_id, with_for_update=True)
    if not entry:
        raise HTTPException(status_code=404, detail="Waitlist entry not found")

    require_restaurant_access(entry.restaurant_id, current_user, db)

    if entry.status not in ("waiting", "notified"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot convert an entry with status '{entry.status}'",
        )

    payload = ReservationCreate(
        restaurant_id=entry.restaurant_id,
        party_size=entry.party_size,
        reservation_date=entry.requested_date,
        reservation_start=entry.requested_time,
        notes=entry.notes,
    )

    from app.models.user import User

    guest = db.get(User, entry.user_id)
    if not guest:
        raise HTTPException(status_code=404, detail="Guest user not found")

    # Reservation service triggers confirmation notification + email (best effort).
    # Staff may seat a waitlisted guest a little after the time they asked for.
    reservation = svc_create(
        db, payload, guest, source="staff", by_restaurant_staff=True
    )

    entry.status = "confirmed"
    db.commit()

    return reservation
