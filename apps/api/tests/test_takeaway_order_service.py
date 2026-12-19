"""Tests for takeaway order placement — payment-path safety."""

from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models.daily_menu import DailyMenu, DailyMenuItem
from app.models.restaurant import Restaurant
from app.schemas.takeaway_order import (
    TakeawayOrderCreate,
    TakeawayOrderItemCreate,
    TakeawayOrderStatusUpdate,
)
from app.services import takeaway_order_service


def _seed_menu(client, db, portions=5, price="12.50"):
    """Create a takeaway restaurant with one active daily menu item."""
    res = client.post(
        "/takeaway/signup",
        json={
            "business_name": "Bar Pago",
            "full_name": "Pago Owner",
            "email": "takeawayowner@example.com",
            "tax_id": "B12345674",
            "password": "TestPass123!",
            "neighborhood": "Old Town",
        },
    )
    assert res.status_code == 201, res.text
    restaurant = db.query(Restaurant).first()

    menu = DailyMenu(
        restaurant_id=restaurant.id, menu_date=date.today(), is_active=True
    )
    db.add(menu)
    db.flush()
    item = DailyMenuItem(
        menu_id=menu.id,
        name="Paella",
        price=Decimal(price),
        portions_total=portions,
        portions_remaining=portions,
        sort_order=0,
    )
    db.add(item)
    db.flush()
    return menu, item


def _order(menu_id, item_id, quantity=2):
    return TakeawayOrderCreate(
        menu_id=menu_id,
        customer_name="Ana",
        customer_phone="600000000",
        pickup_time="13:30",
        notes=None,
        items=[TakeawayOrderItemCreate(menu_item_id=item_id, quantity=quantity)],
    )


class TestPayOnPickup:
    def test_on_pickup_order_is_not_marked_paid(self, client, db, monkeypatch):
        """The default mode records an order the bar still has to collect for.

        `on_pickup` must not be spelled `paid`: the bar reads this field to know
        whether to charge the customer at the counter. Marking it paid would
        tell them the money is already in.
        """
        menu, item = _seed_menu(db=db, client=client, price="8.00")

        order, checkout_url = takeaway_order_service.place_order(
            db, _order(menu.id, item.id, quantity=1)
        )
        assert checkout_url is None
        assert order.payment_status == "on_pickup"


class TestPortionInventory:
    def test_order_down_to_zero_then_refuses_next(self, client, db, monkeypatch):
        """Ordering the last portions succeeds; the next order is refused (409).

        Locks the sold-out guard end-to-end. The concurrency guarantee itself
        is the SELECT..FOR UPDATE row lock, which SQLite cannot exercise.
        """
        menu, item = _seed_menu(db=db, client=client, portions=2)
        # Default mode is on_pickup, so no processor is involved.
        monkeypatch.setenv("ENVIRONMENT", "development")

        order, _ = takeaway_order_service.place_order(
            db, _order(menu.id, item.id, quantity=2)
        )
        assert order.payment_status == "on_pickup"
        assert item.portions_remaining == 0

        with pytest.raises(HTTPException) as exc_info:
            takeaway_order_service.place_order(db, _order(menu.id, item.id, quantity=1))
        assert exc_info.value.status_code == 409
        assert item.portions_remaining == 0  # unchanged


class TestOrderInputBounds:
    def test_quantity_over_cap_is_rejected(self, client, db):
        menu, item = _seed_menu(db=db, client=client)
        res = client.post(
            "/api/v1/takeaway-orders",
            json={
                "menu_id": menu.id,
                "customer_name": "Ana",
                "items": [{"menu_item_id": item.id, "quantity": 999}],
            },
        )
        assert res.status_code == 422

    def test_too_many_line_items_is_rejected(self, client, db):
        menu, item = _seed_menu(db=db, client=client)
        res = client.post(
            "/api/v1/takeaway-orders",
            json={
                "menu_id": menu.id,
                "customer_name": "Ana",
                "items": [{"menu_item_id": item.id, "quantity": 1}] * 51,
            },
        )
        assert res.status_code == 422


class TestOrderStatusTransitions:
    def _place(self, client, db, monkeypatch):
        menu, item = _seed_menu(db=db, client=client, portions=10)
        monkeypatch.setenv("ENVIRONMENT", "development")
        order, _ = takeaway_order_service.place_order(
            db, _order(menu.id, item.id, quantity=1)
        )
        return order

    def _set(self, db, order, status):
        return takeaway_order_service.update_order_status(
            db, order.id, order.restaurant_id, TakeawayOrderStatusUpdate(status=status)
        )

    def test_forward_transitions_allowed(self, client, db, monkeypatch):
        order = self._place(client, db, monkeypatch)
        assert self._set(db, order, "ready").status == "ready"
        assert self._set(db, order, "picked_up").status == "picked_up"

    def test_transition_from_terminal_is_rejected(self, client, db, monkeypatch):
        order = self._place(client, db, monkeypatch)
        self._set(db, order, "picked_up")
        with pytest.raises(HTTPException) as exc_info:
            self._set(db, order, "ready")
        assert exc_info.value.status_code == 409

    def test_cancelled_cannot_be_reactivated(self, client, db, monkeypatch):
        order = self._place(client, db, monkeypatch)
        self._set(db, order, "cancelled")
        with pytest.raises(HTTPException) as exc_info:
            self._set(db, order, "ready")
        assert exc_info.value.status_code == 409


class TestPublicOrderStatus:
    def test_status_endpoint_returns_payment_status(self, client, db, monkeypatch):
        """The public confirmation page can read real payment status by UUID."""
        menu, item = _seed_menu(db=db, client=client, price="9.00")
        monkeypatch.setenv("ENVIRONMENT", "development")

        order, _ = takeaway_order_service.place_order(
            db, _order(menu.id, item.id, quantity=1)
        )

        res = client.get(f"/api/v1/takeaway-orders/status/{order.id}")
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["order_number"] == order.order_number
        assert body["payment_status"] == "on_pickup"
        # Slim response must not leak phone or item detail.
        assert "customer_phone" not in body
        assert "items" not in body

    def test_status_endpoint_404_for_unknown_id(self, client):
        res = client.get("/api/v1/takeaway-orders/status/does-not-exist")
        assert res.status_code == 404
