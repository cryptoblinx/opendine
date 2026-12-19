"""Public endpoints for booking without an account.

No session is read: a logged-in diner who uses these still books as a guest.
"""

from fastapi import APIRouter, Request, status

from app.core.limiter import limiter
from app.deps import DbSession
from app.schemas.guest_reservation import (
    GuestReservationCreate,
    GuestReservationCreated,
    GuestReservationToken,
    GuestReservationView,
)
from app.services.guest_booking_service import (
    cancel_guest_reservation,
    create_guest_reservation,
    look_up_guest_reservation,
)

router = APIRouter(prefix="/reservations/guest", tags=["reservations"])


@router.post(
    "",
    response_model=GuestReservationCreated,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
def create(request: Request, payload: GuestReservationCreate, db: DbSession):
    return create_guest_reservation(db, payload)


@router.post("/lookup", response_model=GuestReservationView)
@limiter.limit("10/minute")
def lookup(request: Request, payload: GuestReservationToken, db: DbSession):
    return look_up_guest_reservation(db, payload.token)


@router.post("/cancel", response_model=GuestReservationView)
@limiter.limit("10/minute")
def cancel(request: Request, payload: GuestReservationToken, db: DbSession):
    return cancel_guest_reservation(db, payload.token)
