"""Never offer a table the booking will then refuse.

On a live call the concierge checked availability for a restaurant, was told
8:45pm was free, took the caller's name, read the details back, got an
explicit yes — and then create_reservation refused with "Restaurant is not
accepting reservations", because the restaurant was suspended. The agent
handled it honestly: it escalated rather than pretend. But it should never
have been put in that position.

Two functions were answering the same question differently. Availability asked
only whether a slot was free; booking also asked whether this restaurant may
take bookings at all. Now both ask one function.
"""

from datetime import date, timedelta

import pytest

from app.models.restaurant import Restaurant
from app.services.reservation import restaurant_accepts_reservations

TOMORROW = (date.today() + timedelta(days=1)).isoformat()


def _restaurant(**kwargs) -> Restaurant:
    r = Restaurant(
        slug=kwargs.pop("slug", "bar-accepts"),
        name="Bar Accepts",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    r.owner_id = "owner-accepts"
    r.is_active = True
    r.approval_status = "approved"
    for key, value in kwargs.items():
        setattr(r, key, value)
    return r


class TestWhoMayTakeBookings:
    def test_an_approved_active_restaurant_may(self):
        assert restaurant_accepts_reservations(_restaurant()) is True

    def test_a_suspended_one_may_not(self):
        assert (
            restaurant_accepts_reservations(_restaurant(approval_status="suspended"))
            is False
        )

    def test_one_still_pending_approval_may_not(self):
        assert (
            restaurant_accepts_reservations(_restaurant(approval_status="pending"))
            is False
        )

    def test_an_inactive_one_may_not(self):
        assert restaurant_accepts_reservations(_restaurant(is_active=False)) is False


class TestAvailabilityAnswersTheSameQuestion:
    @pytest.fixture()
    def suspended(self, db) -> Restaurant:
        r = _restaurant(slug="bar-suspended", approval_status="suspended")
        db.add(r)
        db.commit()
        return r

    def test_it_offers_nothing_when_booking_would_refuse(self, db, suspended):
        from app.services.concierge_tools import tool_check_availability

        result = tool_check_availability(db, suspended, TOMORROW, 2)

        assert result.get("available") is not True

    def test_it_says_why_in_terms_the_model_can_act_on(self, db, suspended):
        from app.services.concierge_tools import tool_check_availability

        result = tool_check_availability(db, suspended, TOMORROW, 2)

        # The model reads this and tells the caller something true, instead of
        # offering a time and failing at the last step.
        assert "error" in result or "message" in result
        text = str(result.get("error") or result.get("message")).lower()
        assert "reserva" in text or "reservation" in text

    def test_booking_refuses_the_same_restaurant(self, db, suspended):
        # The two must agree; this is the half that was already right.
        from fastapi import HTTPException

        from app.schemas.reservation import ReservationCreate
        from app.services.reservation import create_reservation

        payload = ReservationCreate(
            restaurant_id=suspended.id,
            party_size=2,
            reservation_date=date.today() + timedelta(days=1),
            reservation_start="20:45",
        )
        with pytest.raises(HTTPException) as raised:
            create_reservation(db, payload, None, source="voice")

        assert raised.value.status_code in (400, 404)
