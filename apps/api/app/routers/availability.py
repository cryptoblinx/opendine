from datetime import date
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Request

from app.core.limiter import limiter
from app.models.restaurant import Restaurant
from app.schemas.availability import AvailabilityResponse
from app.schemas.restaurant import TableZone
from app.deps import DbSession
from app.services.availability import compute_availability

router = APIRouter(prefix="/availability", tags=["availability"])


@router.get("", response_model=AvailabilityResponse)
@limiter.limit("30/minute")
def get_availability(
    request: Request,
    db: DbSession,
    restaurant_id: str = Query(...),
    date: date = Query(...),
    party_size: int = Query(..., ge=1, le=20),
    zone: Optional[TableZone] = Query(None),
):
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant or not restaurant.is_active:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return compute_availability(db, restaurant, date, party_size, zone=zone)
