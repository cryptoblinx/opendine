from datetime import date
import logging

from fastapi import APIRouter, HTTPException, Query, Request, status
from sqlalchemy import func

from app.core.limiter import limiter
from app.deps import (
    CurrentUser,
    DbSession,
    has_restaurant_access,
    require_restaurant_access,
)
from app.models.reservation import Reservation
from app.schemas.common import PaginatedResponse
from app.schemas.reservation import (
    ReservationCreate,
    ReservationRead,
    ReservationUpdate,
)
from app.services.reservation import cancel_reservation as svc_cancel
from app.services.reservation import create_reservation as svc_create

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/reservations", tags=["reservations"])


@router.post("", response_model=ReservationRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def create(
    request: Request,
    payload: ReservationCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    return svc_create(
        db,
        payload,
        current_user,
        source=payload.source or "app",
        by_restaurant_staff=has_restaurant_access(
            payload.restaurant_id, current_user, db
        ),
    )


@router.get("/me", response_model=list[ReservationRead])
def my_reservations(current_user: CurrentUser, db: DbSession):
    return (
        db.query(Reservation)
        .filter(Reservation.user_id == current_user.id)
        .order_by(
            Reservation.reservation_date.desc(), Reservation.reservation_start.desc()
        )
        .all()
    )


# FastAPI matches routes in definition order.
# Keep /restaurant/{id} before /{reservation_id}.
@router.get(
    "/restaurant/{restaurant_id}", response_model=PaginatedResponse[ReservationRead]
)
def restaurant_reservations(
    restaurant_id: str,
    date: date | None = Query(None),
    # Both inclusive. The dashboard's calendar asks for one month at a time.
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=200),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    q = db.query(Reservation).filter(Reservation.restaurant_id == restaurant_id)
    if date:
        q = q.filter(Reservation.reservation_date == date)
    if date_from:
        q = q.filter(Reservation.reservation_date >= date_from)
    if date_to:
        q = q.filter(Reservation.reservation_date <= date_to)
    if status_filter:
        q = q.filter(Reservation.status == status_filter)
    q = q.order_by(Reservation.reservation_date.desc(), Reservation.reservation_start)
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return PaginatedResponse(
        items=items, total=total, page=page, size=size, pages=(total + size - 1) // size
    )


@router.get("/restaurant/{restaurant_id}/stats")
def restaurant_stats(
    restaurant_id: str,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    """Aggregate counts for the dashboard overview."""
    require_restaurant_access(restaurant_id, current_user, db)
    from app.core.timezone import default_today

    today = default_today()
    base = db.query(Reservation).filter(Reservation.restaurant_id == restaurant_id)
    today_q = base.filter(Reservation.reservation_date == today)
    return {
        "today_total": today_q.count(),
        "today_confirmed": today_q.filter(Reservation.status == "confirmed").count(),
        "today_guests": db.query(func.sum(Reservation.party_size))
        .filter(
            Reservation.restaurant_id == restaurant_id,
            Reservation.reservation_date == today,
            Reservation.status == "confirmed",
        )
        .scalar()
        or 0,
        "total_all_time": base.count(),
        "confirmed_all_time": base.filter(Reservation.status == "confirmed").count(),
    }


@router.get("/{reservation_id}", response_model=ReservationRead)
def get_reservation(reservation_id: str, current_user: CurrentUser, db: DbSession):
    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if reservation.user_id != current_user.id:
        require_restaurant_access(reservation.restaurant_id, current_user, db)
    return reservation


@router.patch("/{reservation_id}", response_model=ReservationRead)
def update_reservation(
    reservation_id: str,
    payload: ReservationUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if current_user.role == "diner":
        if reservation.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        if payload.status and payload.status not in ("cancelled",):
            raise HTTPException(
                status_code=403, detail="Diners can only cancel reservations"
            )
    else:
        require_restaurant_access(reservation.restaurant_id, current_user, db)

    updates = payload.model_dump(exclude_unset=True)
    previous_status = reservation.status
    new_status = updates.get("status")
    for field, value in updates.items():
        setattr(reservation, field, value)
    db.commit()
    db.refresh(reservation)

    # Trigger client-facing emails via notification service, but never block patch success.
    if new_status == "cancelled" and previous_status != "cancelled":
        try:
            from app.services.notification_service import send_cancellation_notice

            send_cancellation_notice(db, reservation)
        except Exception:
            logger.exception(
                "Cancellation notification failed reservation_id=%s", reservation.id
            )
    elif updates and new_status != "cancelled":
        try:
            from app.services.notification_service import send_reservation_update

            send_reservation_update(db, reservation)
        except Exception:
            logger.exception(
                "Reservation update notification failed reservation_id=%s",
                reservation.id,
            )

    if new_status == "completed":
        try:
            from app.services.notification_service import (
                send_review_request_notification,
            )

            send_review_request_notification(db, reservation)
        except Exception:
            logger.exception(
                "Review request notification failed reservation_id=%s", reservation.id
            )

    if new_status in ("completed", "no_show", "cancelled"):
        try:
            from app.services.guest_profile_service import record_status_change

            record_status_change(db, reservation, new_status)
        except Exception:
            logger.exception(
                "GuestProfile status_change failed reservation_id=%s", reservation.id
            )

    return reservation


@router.delete("/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_reservation(reservation_id: str, current_user: CurrentUser, db: DbSession):
    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if reservation.user_id != current_user.id:
        if current_user.role not in (
            "platform_admin",
            "restaurant_admin",
            "restaurant_staff",
        ):
            raise HTTPException(status_code=403, detail="Access denied")
        require_restaurant_access(reservation.restaurant_id, current_user, db)

    svc_cancel(db, reservation)
