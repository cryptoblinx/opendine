import logging
from datetime import date

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.limiter import limiter
from app.deps import CurrentApiKey, DbSession
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.agent import (
    AgentAvailabilityResponse,
    AgentAvailabilitySlot,
    AgentReservationCreate,
    AgentReservationResponse,
    AgentRestaurantInfo,
)
from app.schemas.reservation import ReservationCreate
from app.services.availability import compute_availability
from app.services.reservation import cancel_reservation as svc_cancel
from app.services.reservation import create_reservation as svc_create

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["agent"])


def _get_restaurant(slug: str, db: Session) -> Restaurant:
    restaurant = (
        db.query(Restaurant)
        .filter(Restaurant.slug == slug, Restaurant.is_active.is_(True))
        .first()
    )
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


# ─── Public endpoints (no API key required) ───────────────────────────────────


@router.get("/restaurants/{slug}", response_model=AgentRestaurantInfo)
def get_restaurant_info(slug: str, db: DbSession):
    r = _get_restaurant(slug, db)
    return AgentRestaurantInfo(
        id=r.id,
        slug=r.slug,
        name=r.name,
        description=r.description,
        city=r.city,
        address=r.address,
        cuisine_type=r.cuisine_type,
        price_range=r.price_range,
        min_party_size=1,
        max_party_size=20,
        agent_bookings_enabled=r.agent_bookings_enabled,
    )


@router.get(
    "/restaurants/{slug}/availability", response_model=AgentAvailabilityResponse
)
@limiter.limit("60/minute")
def get_availability(
    request: Request,
    slug: str,
    db: DbSession,
    date: date = Query(...),
    party_size: int = Query(..., ge=1, le=20),
):
    r = _get_restaurant(slug, db)
    result = compute_availability(db, r, date, party_size)
    return AgentAvailabilityResponse(
        restaurant_id=r.id,
        restaurant_name=r.name,
        date=date,
        party_size=party_size,
        slots=[
            AgentAvailabilitySlot(
                time=slot.time,
                available=slot.available,
                tables_available=slot.tables_available,
            )
            for slot in result.slots
        ],
        suggested_alternatives=result.suggested_alternatives,
    )


# ─── Authenticated endpoints (API key required) ───────────────────────────────


@router.post(
    "/restaurants/{slug}/reservations",
    response_model=AgentReservationResponse,
    status_code=201,
)
@limiter.limit("20/minute")
def agent_book_reservation(
    request: Request,
    slug: str,
    payload: AgentReservationCreate,
    db: DbSession,
    api_key: CurrentApiKey,
):
    r = _get_restaurant(slug, db)

    if not r.agent_bookings_enabled:
        raise HTTPException(
            status_code=403,
            detail="Restaurant is not accepting AI agent bookings",
        )

    if api_key.restaurant_id and api_key.restaurant_id != r.id:
        raise HTTPException(
            status_code=403,
            detail="API key not authorized for this restaurant",
        )

    agent_user = db.get(User, settings.AGENT_PLATFORM_USER_ID)
    if not agent_user:
        raise HTTPException(
            status_code=500,
            detail="Agent user not configured — run the database migrations",
        )

    guest_info = (
        f"Agent booking for: {payload.guest_name}"
        f" ({payload.guest_email}, {payload.guest_phone})"
    )

    create_payload = ReservationCreate(
        restaurant_id=r.id,
        party_size=payload.party_size,
        reservation_date=payload.date,
        reservation_start=payload.time,
        notes=payload.notes,
        special_requests=guest_info,
    )

    reservation = svc_create(db, create_payload, agent_user, source="agent")

    return _reservation_response(reservation, r)


@router.get(
    "/reservations/{confirmation_code}", response_model=AgentReservationResponse
)
def get_agent_reservation(
    confirmation_code: str,
    db: DbSession,
    api_key: CurrentApiKey,
):
    reservation = db.get(Reservation, confirmation_code)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if api_key.restaurant_id and api_key.restaurant_id != reservation.restaurant_id:
        raise HTTPException(status_code=403, detail="Access denied")

    r = db.get(Restaurant, reservation.restaurant_id)
    return _reservation_response(reservation, r)


@router.delete("/reservations/{confirmation_code}")
def cancel_agent_reservation(
    confirmation_code: str,
    db: DbSession,
    api_key: CurrentApiKey,
):
    reservation = db.get(Reservation, confirmation_code)
    if not reservation:
        raise HTTPException(status_code=404, detail="Reservation not found")

    if api_key.restaurant_id and api_key.restaurant_id != reservation.restaurant_id:
        raise HTTPException(status_code=403, detail="Access denied")

    if reservation.status == "cancelled":
        raise HTTPException(status_code=400, detail="Reservation already cancelled")

    svc_cancel(db, reservation)
    return {"message": "Reservation cancelled", "confirmation_code": confirmation_code}


def _reservation_response(
    reservation: Reservation, restaurant: Restaurant | None
) -> AgentReservationResponse:
    return AgentReservationResponse(
        reservation_id=reservation.id,
        confirmation_code=reservation.id,
        status=reservation.status,
        date=reservation.reservation_date,
        time=str(reservation.reservation_start)[:5],
        party_size=reservation.party_size,
        restaurant_name=restaurant.name if restaurant else "",
        restaurant_slug=restaurant.slug if restaurant else "",
        guest_info=reservation.special_requests or "",
        created_at=reservation.created_at.isoformat(),
    )
