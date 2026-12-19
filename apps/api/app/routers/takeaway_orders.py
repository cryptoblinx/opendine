from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from app.core.limiter import limiter
from app.deps import DbSession, get_current_takeaway_restaurant
from app.models.restaurant import Restaurant
from app.schemas.takeaway_order import (
    TakeawayOrderCheckoutResponse,
    TakeawayOrderCreate,
    TakeawayOrderResponse,
    TakeawayOrderStatusResponse,
    TakeawayOrderStatusUpdate,
)
from app.services import takeaway_order_service

router = APIRouter(prefix="/takeaway-orders", tags=["takeaway-orders"])

RestaurantOwner = Annotated[Restaurant, Depends(get_current_takeaway_restaurant)]


@router.post("", response_model=TakeawayOrderCheckoutResponse, status_code=201)
@limiter.limit("10/minute")
def place_order(request: Request, data: TakeawayOrderCreate, db: DbSession):
    """Public endpoint — no auth required. Customer places order."""
    order, checkout_url = takeaway_order_service.place_order(db, data)
    return TakeawayOrderCheckoutResponse(order=order, checkout_url=checkout_url)


@router.get("/status/{order_id}", response_model=TakeawayOrderStatusResponse)
def get_order_status(order_id: str, db: DbSession):
    """Public — the customer confirmation page polls real payment status here,
    keyed by the order's unguessable UUID (never the 4-digit order number)."""
    order = takeaway_order_service.get_order_by_id(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.get("", response_model=list[TakeawayOrderResponse])
def list_orders(db: DbSession, restaurant: RestaurantOwner, menu_id: str | None = None):
    return takeaway_order_service.list_orders_for_restaurant(db, restaurant.id, menu_id)


@router.patch("/{order_id}/status", response_model=TakeawayOrderResponse)
def update_status(
    order_id: str,
    data: TakeawayOrderStatusUpdate,
    db: DbSession,
    restaurant: RestaurantOwner,
):
    return takeaway_order_service.update_order_status(db, order_id, restaurant.id, data)
