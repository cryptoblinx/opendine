"""
Unit tests for the WhatsApp AI Concierge tool implementations.
"""

from datetime import date, time, timedelta
from unittest.mock import MagicMock, patch

from app.services.concierge_tools import (
    WHATSAPP_PLACEHOLDER_PASSWORD,
    clean_guest_name,
    tool_check_availability,
    tool_create_reservation,
    tool_cancel_reservation,
    tool_get_restaurant_info,
    tool_get_my_reservations,
    tool_escalate_to_staff,
    TOOLS,
)

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
TOMORROW_STR = TOMORROW.isoformat()


def make_restaurant(**kwargs):
    r = MagicMock()
    # A MagicMock answers any attribute with another MagicMock, which equals no
    # string — so every state check silently reads as "not that". These two
    # are what a real, bookable row looks like, and availability now asks for
    # them: it used to offer tables at restaurants that could not take a
    # booking.
    r.approval_status = "approved"
    r.is_active = True
    r.id = "rest-1"
    r.name = "Test Bar"
    r.address = "Test Street 1"
    r.city = "Valencia"
    r.postal_code = "46001"
    r.country = "ES"
    r.phone = "+34666111222"
    r.email = "info@example.com"
    r.website = "https://example.com"
    r.cuisine_type = "spanish"
    r.price_range = 2
    r.description = "Traditional Spanish cuisine"
    r.reservation_policy = "Call to confirm"
    r.cancellation_policy = "Cancel 2h before"
    r.deposit_required = False
    r.deposit_amount_cents = 0
    r.whatsapp_enabled = True
    r.whatsapp_greeting = None
    r.hours = []
    for k, v in kwargs.items():
        setattr(r, k, v)
    return r


def make_user(**kwargs):
    u = MagicMock()
    u.id = "user-1"
    u.phone = "+34666000000"
    u.full_name = "Test User"
    u.email = "test@example.com"
    for k, v in kwargs.items():
        setattr(u, k, v)
    return u


def make_hours_entries():
    """Create hours for Mon-Sun 13:00-16:00 + 20:00-23:30."""
    entries = []
    for day in range(7):
        for opens, closes in [("13:00", "16:00"), ("20:00", "23:30")]:
            h = MagicMock()
            h.day_of_week = day
            h.opens_at = opens
            h.closes_at = closes
            h.is_closed = False
            entries.append(h)
    return entries


# ─── Tool definitions ───────────────────────────────────────────────────────


class TestToolDefinitions:
    def test_all_tools_have_required_fields(self):
        for tool in TOOLS:
            assert "name" in tool
            assert "description" in tool
            assert "input_schema" in tool
            assert tool["input_schema"]["type"] == "object"

    def test_tool_count(self):
        assert len(TOOLS) == 7

    def test_tool_names(self):
        names = {t["name"] for t in TOOLS}
        assert names == {
            "check_availability",
            "create_reservation",
            "cancel_reservation",
            "modify_reservation",
            "get_restaurant_info",
            "get_my_reservations",
            "escalate_to_staff",
        }


# ─── check_availability ─────────────────────────────────────────────────────


class TestCheckAvailability:
    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.compute_availability")
    def test_available_slots(self, mock_compute, mock_today):
        mock_today.return_value = TODAY
        slot1 = MagicMock(available=True, time="20:00")
        slot2 = MagicMock(available=True, time="20:30")
        slot3 = MagicMock(available=False, time="21:00")
        mock_compute.return_value = MagicMock(
            slots=[slot1, slot2, slot3],
            suggested_alternatives=[],
        )

        db = MagicMock()
        restaurant = make_restaurant()
        result = tool_check_availability(db, restaurant, TOMORROW_STR, 4)

        assert result["available"] is True
        assert "20:00" in result["available_times"]
        assert "20:30" in result["available_times"]
        assert result["total_slots"] == 2

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.compute_availability")
    def test_no_availability(self, mock_compute, mock_today):
        mock_today.return_value = TODAY
        mock_compute.return_value = MagicMock(
            slots=[MagicMock(available=False, time="20:00")],
            suggested_alternatives=["2026-03-26"],
        )

        db = MagicMock()
        result = tool_check_availability(db, make_restaurant(), TOMORROW_STR, 4)
        assert result["available"] is False

    @patch("app.services.concierge_tools.restaurant_today")
    def test_past_date(self, mock_today):
        mock_today.return_value = TODAY
        result = tool_check_availability(
            MagicMock(), make_restaurant(), "2026-03-20", 4
        )
        assert "error" in result

    def test_invalid_date(self):
        result = tool_check_availability(
            MagicMock(), make_restaurant(), "not-a-date", 4
        )
        assert "error" in result

    @patch("app.services.concierge_tools.restaurant_today")
    def test_invalid_party_size(self, mock_today):
        mock_today.return_value = TODAY
        result = tool_check_availability(
            MagicMock(), make_restaurant(), TOMORROW_STR, 0
        )
        assert "error" in result
        result = tool_check_availability(
            MagicMock(), make_restaurant(), TOMORROW_STR, 21
        )
        assert "error" in result

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.compute_availability")
    def test_preferred_time_sorting(self, mock_compute, mock_today):
        mock_today.return_value = TODAY
        slots = [
            MagicMock(available=True, time="13:00"),
            MagicMock(available=True, time="20:00"),
            MagicMock(available=True, time="21:00"),
        ]
        mock_compute.return_value = MagicMock(slots=slots, suggested_alternatives=[])

        result = tool_check_availability(
            MagicMock(), make_restaurant(), TOMORROW_STR, 2, preferred_time="20:30"
        )
        assert result["available"] is True
        # 20:00 and 21:00 should be closest to 20:30
        assert result["available_times"][0] in ("20:00", "21:00")


# ─── create_reservation ─────────────────────────────────────────────────────


class TestCreateReservation:
    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.create_reservation")
    def test_successful_booking(self, mock_create, mock_today):
        mock_today.return_value = TODAY
        reservation = MagicMock()
        reservation.id = "res-1"
        reservation.reservation_date = TOMORROW
        reservation.reservation_start = time(20, 0)
        reservation.party_size = 4
        reservation.table.name = "Table 3"
        reservation.special_requests = "Cumpleaños"
        mock_create.return_value = reservation

        db = MagicMock()
        db.query.return_value.filter.return_value.count.return_value = 0

        result = tool_create_reservation(
            db,
            make_restaurant(),
            make_user(),
            TOMORROW_STR,
            "20:00",
            4,
            "Cumpleaños",
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )
        assert result["success"] is True
        assert result["reservation_id"] == "res-1"
        assert result["party_size"] == 4

    @patch("app.services.concierge_tools.restaurant_today")
    def test_past_date(self, mock_today):
        mock_today.return_value = TODAY
        result = tool_create_reservation(
            MagicMock(),
            make_restaurant(),
            make_user(),
            "2026-03-20",
            "20:00",
            4,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )
        assert "error" in result

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.create_reservation")
    def test_booking_failure(self, mock_create, mock_today):
        mock_today.return_value = TODAY
        from fastapi import HTTPException

        mock_create.side_effect = HTTPException(
            status_code=400, detail="No tables available"
        )

        db = MagicMock()
        db.query.return_value.filter.return_value.count.return_value = 0

        result = tool_create_reservation(
            db,
            make_restaurant(),
            make_user(),
            TOMORROW_STR,
            "20:00",
            4,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )
        assert "error" in result
        assert "No tables available" in result["error"]


class TestGuestName:
    """WhatsApp bookings used to show "WhatsApp Guest" in the panel and the CRM.

    The booking user of a diner first seen on WhatsApp is a placeholder account,
    and the tool had no field for the diner's name, so the model put it in
    special_requests. The name is now required and names the placeholder.
    """

    def _booked(self, mock_create):
        reservation = MagicMock()
        reservation.id = "res-1"
        reservation.reservation_date = TOMORROW
        reservation.reservation_start = time(21, 0)
        reservation.party_size = 4
        reservation.table.name = "M1"
        reservation.special_requests = None
        mock_create.return_value = reservation
        db = MagicMock()
        db.query.return_value.filter.return_value.count.return_value = 0
        return db

    def test_schema_requires_guest_name(self):
        tool = next(t for t in TOOLS if t["name"] == "create_reservation")
        assert "guest_name" in tool["input_schema"]["required"]

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.create_reservation")
    def test_missing_name_books_nothing_and_asks_for_it(self, mock_create, mock_today):
        mock_today.return_value = TODAY
        for missing in (None, "", "   "):
            result = tool_create_reservation(
                MagicMock(),
                make_restaurant(),
                make_user(),
                TOMORROW_STR,
                "21:00",
                4,
                guest_name=missing,
            )
            assert "guest_name" in result["error"]
        mock_create.assert_not_called()

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.create_reservation")
    def test_placeholder_account_takes_the_diners_name(self, mock_create, mock_today):
        mock_today.return_value = TODAY
        db = self._booked(mock_create)
        user = make_user(
            full_name="WhatsApp Guest", hashed_password=WHATSAPP_PLACEHOLDER_PASSWORD
        )

        tool_create_reservation(
            db,
            make_restaurant(),
            user,
            TOMORROW_STR,
            "21:00",
            4,
            guest_name="  Laura   Martínez ",
            customer_confirmed=True,
        )

        assert user.full_name == "Laura Martínez"

    @patch("app.services.concierge_tools.restaurant_today")
    @patch("app.services.concierge_tools.create_reservation")
    def test_registered_account_keeps_its_own_name(self, mock_create, mock_today):
        mock_today.return_value = TODAY
        db = self._booked(mock_create)
        user = make_user(
            full_name="Laura Martínez Ruiz", hashed_password="$2b$12$realhash"
        )

        tool_create_reservation(
            db,
            make_restaurant(),
            user,
            TOMORROW_STR,
            "21:00",
            4,
            guest_name="Laura",
            customer_confirmed=True,
        )

        assert user.full_name == "Laura Martínez Ruiz"

    def test_name_is_capped(self):
        assert len(clean_guest_name("x" * 500)) == 120


class TestGuestNameEndToEnd:
    """Through the real service and database: what the panel would list."""

    def test_whatsapp_booking_is_listed_under_the_diners_name(self, db, restaurant):
        from app.models.reservation import Reservation
        from app.models.restaurant import Restaurant
        from app.services.concierge_service import find_or_create_user

        venue = db.get(Restaurant, restaurant["id"])
        diner = find_or_create_user(db, "+34600000099")
        assert diner.full_name == "WhatsApp Guest"

        result = tool_create_reservation(
            db,
            venue,
            diner,
            (date.today() + timedelta(days=2)).isoformat(),
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )

        assert result.get("success"), result
        booking = db.get(Reservation, result["reservation_id"])
        assert booking.user.full_name == "Laura Martínez"


# ─── cancel_reservation ─────────────────────────────────────────────────────


class TestCancelReservation:
    @patch("app.services.concierge_tools.cancel_reservation")
    def test_cancel_by_id(self, mock_cancel):
        db = MagicMock()
        reservation = MagicMock()
        reservation.id = "res-1"
        reservation.restaurant_id = "rest-1"
        reservation.user_id = "user-1"
        reservation.reservation_date = TOMORROW
        reservation.reservation_start = time(20, 0)
        reservation.party_size = 4
        reservation.status = "confirmed"
        db.get.return_value = reservation
        mock_cancel.return_value = reservation

        result = tool_cancel_reservation(db, make_restaurant(), make_user(), "res-1")
        assert result["success"] is True

    @patch("app.services.concierge_tools.cancel_reservation")
    def test_cancel_by_id_rejects_other_customers_reservation(self, mock_cancel):
        """A reservation_id owned by another guest (same restaurant)
        must not be cancellable, and cancel_reservation must never run."""
        db = MagicMock()
        reservation = MagicMock()
        reservation.id = "res-1"
        reservation.restaurant_id = "rest-1"  # same restaurant
        reservation.user_id = "other-user"  # different customer
        reservation.status = "confirmed"
        db.get.return_value = reservation

        result = tool_cancel_reservation(db, make_restaurant(), make_user(), "res-1")
        assert "error" in result
        mock_cancel.assert_not_called()

    def test_reservation_not_found(self):
        db = MagicMock()
        db.get.return_value = None
        result = tool_cancel_reservation(
            db, make_restaurant(), make_user(), "nonexistent"
        )
        assert "error" in result

    @patch("app.services.concierge_tools.cancel_reservation")
    def test_already_cancelled(self, mock_cancel):
        db = MagicMock()
        reservation = MagicMock()
        reservation.restaurant_id = "rest-1"
        reservation.user_id = "user-1"
        reservation.status = "cancelled"
        db.get.return_value = reservation

        result = tool_cancel_reservation(db, make_restaurant(), make_user(), "res-1")
        assert "error" in result
        assert "already" in result["error"]


# ─── get_restaurant_info ────────────────────────────────────────────────────


class TestGetRestaurantInfo:
    def test_address_info(self):
        r = make_restaurant()
        result = tool_get_restaurant_info(r, "address")
        assert result["city"] == "Valencia"
        assert result["address"] == "Test Street 1"

    def test_hours_info(self):
        r = make_restaurant(hours=make_hours_entries())
        result = tool_get_restaurant_info(r, "hours")
        assert "Monday" in result["hours"]
        assert "13:00" in result["hours"]["Monday"]

    def test_policies_info(self):
        r = make_restaurant()
        result = tool_get_restaurant_info(r, "policies")
        assert "reservation_policy" in result

    def test_cuisine_info(self):
        r = make_restaurant()
        result = tool_get_restaurant_info(r, "cuisine")
        assert result["cuisine_type"] == "spanish"

    def test_general_info(self):
        r = make_restaurant()
        result = tool_get_restaurant_info(r, "general")
        assert result["name"] == "Test Bar"


# ─── get_my_reservations ────────────────────────────────────────────────────


class TestGetMyReservations:
    @patch("app.services.concierge_tools.restaurant_today")
    def test_no_reservations(self, mock_today):
        mock_today.return_value = TODAY
        db = MagicMock()
        db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []

        result = tool_get_my_reservations(db, make_restaurant(), make_user())
        assert result["reservations"] == []

    @patch("app.services.concierge_tools.restaurant_today")
    def test_with_reservations(self, mock_today):
        mock_today.return_value = TODAY
        res = MagicMock()
        res.id = "res-1"
        res.reservation_date = TOMORROW
        res.reservation_start = time(20, 0)
        res.party_size = 4
        res.status = "confirmed"
        res.special_requests = None

        db = MagicMock()
        db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [
            res
        ]

        result = tool_get_my_reservations(db, make_restaurant(), make_user())
        assert len(result["reservations"]) == 1
        assert result["reservations"][0]["reservation_id"] == "res-1"


# ─── escalate_to_staff ──────────────────────────────────────────────────────


class TestEscalateToStaff:
    def test_escalation(self):
        result = tool_escalate_to_staff("conv-1", "Customer wants private dining room")
        assert result["escalated"] is True
        assert "private dining" in result["reason"]
