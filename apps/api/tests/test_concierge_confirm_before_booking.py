"""
The concierge must not hold a table until the diner has said yes.

It used to book as soon as it had a name: a diner who asked "¿tenéis sitio el
viernes a las nueve?" and gave their name got a confirmed reservation they had
never agreed to — a held table, a message to the restaurant, and a no-show if
they went elsewhere.

create_reservation now takes customer_confirmed. Anything other than a literal
True books nothing and tells the model to summarise the details and ask.
"""

from datetime import date, timedelta

import pytest

from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.services.concierge_service import build_system_prompt, find_or_create_user
from app.services.concierge_tools import TOOLS, tool_create_reservation

DAY = (date.today() + timedelta(days=3)).isoformat()


def _venue_and_diner(db, restaurant, phone="+34600000777"):
    return db.get(Restaurant, restaurant["id"]), find_or_create_user(db, phone)


class TestTheModelIsToldToAsk:
    def test_schema_requires_customer_confirmed(self):
        tool = next(t for t in TOOLS if t["name"] == "create_reservation")
        assert "customer_confirmed" in tool["input_schema"]["required"]
        assert (
            tool["input_schema"]["properties"]["customer_confirmed"]["type"]
            == "boolean"
        )

    def test_the_prompt_tells_it_to_wait_for_a_yes(self, db, restaurant):
        prompt = build_system_prompt(db.get(Restaurant, restaurant["id"]), db)
        assert "customer_confirmed=true" in prompt
        assert "NEVER book without an explicit yes" in prompt


class TestNothingIsBookedWithoutAYes:
    @pytest.mark.parametrize("unconfirmed", [None, False, "sí", 1, "true"])
    def test_an_unconfirmed_call_books_nothing(self, db, restaurant, unconfirmed):
        venue, diner = _venue_and_diner(db, restaurant)

        result = tool_create_reservation(
            db,
            venue,
            diner,
            DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=unconfirmed,
        )

        assert "error" in result
        assert (
            db.query(Reservation).filter(Reservation.user_id == diner.id).count() == 0
        )

    def test_the_error_carries_the_details_to_read_back(self, db, restaurant):
        venue, diner = _venue_and_diner(db, restaurant)

        error = tool_create_reservation(
            db,
            venue,
            diner,
            DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
        )["error"]

        for detail in ("Laura Martínez", DAY, "20:00", "2"):
            assert detail in error
        assert "customer_confirmed=true" in error

    def test_the_missing_name_is_asked_for_before_the_confirmation(
        self, db, restaurant
    ):
        """With neither, the model needs the name first — it cannot summarise without one."""
        venue, diner = _venue_and_diner(db, restaurant)

        result = tool_create_reservation(db, venue, diner, DAY, "20:00", 2)

        assert "guest_name" in result["error"]


class TestAConfirmedBookingStillWorks:
    def test_confirmed_true_books_the_table(self, db, restaurant):
        venue, diner = _venue_and_diner(db, restaurant)

        result = tool_create_reservation(
            db,
            venue,
            diner,
            DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )

        assert result.get("success"), result
        booking = db.get(Reservation, result["reservation_id"])
        assert booking.status == "confirmed"
        assert booking.user.full_name == "Laura Martínez"

    def test_asking_first_and_booking_after_the_yes_holds_one_table(
        self, db, restaurant
    ):
        """The real sequence: the model asks, is refused, the diner says yes, it books."""
        venue, diner = _venue_and_diner(db, restaurant)

        asked = tool_create_reservation(
            db,
            venue,
            diner,
            DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
        )
        assert "error" in asked

        booked = tool_create_reservation(
            db,
            venue,
            diner,
            DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )

        assert booked.get("success"), booked
        rows = db.query(Reservation).filter(Reservation.user_id == diner.id).all()
        assert [r.status for r in rows] == ["confirmed"]


class TestTheDispatchPassesTheFlag:
    def test_execute_tool_forwards_customer_confirmed(
        self, db, restaurant, monkeypatch
    ):
        """A flag the dispatch drops would gate every booking forever."""
        from app.services import concierge_service

        seen = {}

        def spy(*args, **kwargs):
            seen.update(kwargs)
            return {"success": True, "reservation_id": None}

        monkeypatch.setattr(concierge_service, "tool_create_reservation", spy)
        venue, diner = _venue_and_diner(db, restaurant)

        class _Conversation:
            id = "conv-1"
            reservation_id = None

        concierge_service.execute_tool(
            db,
            venue,
            diner,
            _Conversation(),
            "create_reservation",
            {
                "date": DAY,
                "time": "20:00",
                "party_size": 2,
                "guest_name": "Laura Martínez",
                "customer_confirmed": True,
            },
        )

        assert seen["customer_confirmed"] is True
