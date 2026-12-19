"""Takeaway order placement and management service."""

from __future__ import annotations

import logging
import random
import string

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.daily_menu import DailyMenu, DailyMenuItem
from app.models.takeaway_order import TakeawayOrder, TakeawayOrderItem
from app.schemas.takeaway_order import TakeawayOrderCreate, TakeawayOrderStatusUpdate

logger = logging.getLogger(__name__)


def _generate_order_number() -> str:
    return "".join(random.choices(string.digits, k=4))


def place_order(
    db: Session, data: TakeawayOrderCreate
) -> tuple[TakeawayOrder, str | None]:
    """Place a new takeaway order. Returns (order, checkout_url).

    Every order is paid in person when the diner collects it. The order
    exists only so the food is ready; no payment processor is contacted and
    `checkout_url` is always None (kept so a payment integration can fill it).
    """
    menu = (
        db.query(DailyMenu)
        .filter(DailyMenu.id == data.menu_id, DailyMenu.is_active == True)
        .first()
    )
    if not menu:
        raise HTTPException(status_code=404, detail="Menu not available")

    total = 0
    order_items_data = []

    for item_req in data.items:
        # SELECT ... FOR UPDATE locks the row for the duration of this
        # transaction so two concurrent orders for the last portion can't both
        # pass the availability check and oversell. No-op on SQLite;
        # enforced on Postgres in production.
        item = (
            db.query(DailyMenuItem)
            .filter(
                DailyMenuItem.id == item_req.menu_item_id,
                DailyMenuItem.menu_id == data.menu_id,
            )
            .with_for_update()
            .first()
        )
        if not item:
            raise HTTPException(
                status_code=404, detail=f"Dish not found: {item_req.menu_item_id}"
            )
        if item.portions_remaining < item_req.quantity:
            raise HTTPException(
                status_code=409,
                detail=f"Only {item.portions_remaining} portions of {item.name} left",
            )
        item.portions_remaining -= item_req.quantity
        total += item.price * item_req.quantity
        order_items_data.append((item, item_req.quantity))

    order_number = _generate_order_number()

    order = TakeawayOrder(
        menu_id=data.menu_id,
        restaurant_id=menu.restaurant_id,
        order_number=order_number,
        customer_name=data.customer_name,
        customer_phone=data.customer_phone,
        pickup_time=data.pickup_time,
        total_price=round(total, 2),
        notes=data.notes,
        status="pending",
        payment_status="on_pickup",
    )
    db.add(order)
    db.flush()

    for item, qty in order_items_data:
        db.add(
            TakeawayOrderItem(
                order_id=order.id,
                menu_item_id=item.id,
                name=item.name,
                quantity=qty,
                unit_price=item.price,
            )
        )

    db.commit()
    db.refresh(order)
    return order, None


def get_order_by_id(db: Session, order_id: str) -> TakeawayOrder | None:
    """Fetch a single order by its (unguessable) UUID — used by the public
    confirmation page to read real payment status."""
    return db.query(TakeawayOrder).filter(TakeawayOrder.id == order_id).first()


def list_orders_for_restaurant(
    db: Session, restaurant_id: str, menu_id: str | None = None
) -> list[TakeawayOrder]:
    q = db.query(TakeawayOrder).filter(TakeawayOrder.restaurant_id == restaurant_id)
    if menu_id:
        q = q.filter(TakeawayOrder.menu_id == menu_id)
    return q.order_by(TakeawayOrder.created_at.desc()).all()


# Allowed order status transitions. picked_up and cancelled are terminal; a
# same-status set is a no-op and allowed (idempotent). This rejects conflicting
# concurrent updates (e.g. one staff marks picked_up, another marks ready) and
# un-cancelling a cancelled order.
_ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"pending", "ready", "picked_up", "cancelled"},
    "ready": {"ready", "picked_up", "cancelled"},
    "picked_up": {"picked_up"},
    "cancelled": {"cancelled"},
}


def update_order_status(
    db: Session, order_id: str, restaurant_id: str, data: TakeawayOrderStatusUpdate
) -> TakeawayOrder:
    order = (
        db.query(TakeawayOrder)
        .filter(
            TakeawayOrder.id == order_id,
            TakeawayOrder.restaurant_id == restaurant_id,
        )
        .first()
    )
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    allowed = _ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
    if data.status not in allowed:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from '{order.status}' to '{data.status}'",
        )

    order.status = data.status
    db.commit()
    db.refresh(order)
    return order
