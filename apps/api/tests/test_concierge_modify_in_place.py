"""
Changing a booking over WhatsApp must change THAT booking, in place.

tool_modify_reservation used to cancel the booking and create a new one:
- staff saw a stray "Cancelada" row beside every change;
- the cancel was committed before the new slot was checked, so asking for a
  full slot lost the original booking;
- once create_reservation required guest_name, the create step (called without
  one) failed every time, so ANY change cancelled the booking and rebooked
  nothing.

These run through the real services and database (one table, 1-8 seats).

The test restaurant opens 10:00-22:00 and a party of 2 dines for 90 minutes,
so every time used here ends before closing.
"""

from datetime import date, timedelta

from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.services.concierge_service import find_or_create_user
from app.services.concierge_tools import (
    tool_create_reservation,
    tool_modify_reservation,
)

DAY = (date.today() + timedelta(days=3)).isoformat()


def _booked(db, restaurant, phone="+34600000111", time="20:00", name="Laura Martínez"):
    venue = db.get(Restaurant, restaurant["id"])
    diner = find_or_create_user(db, phone)
    result = tool_create_reservation(
        db, venue, diner, DAY, time, 2, guest_name=name, customer_confirmed=True
    )
    assert result.get("success"), result
    return venue, diner, result["reservation_id"]


def _rows(db, user):
    return db.query(Reservation).filter(Reservation.user_id == user.id).all()


class TestModifyInPlace:
    def test_adding_a_note_keeps_one_booking_and_no_cancelled_row(self, db, restaurant):
        venue, diner, booking_id = _booked(db, restaurant)

        result = tool_modify_reservation(
            db,
            venue,
            diner,
            reservation_id=booking_id,
            special_requests="Una persona celíaca",
        )

        assert result.get("success"), result
        assert result["reservation_id"] == booking_id
        rows = _rows(db, diner)
        assert len(rows) == 1
        assert rows[0].status == "confirmed"
        assert rows[0].special_requests == "Una persona celíaca"

    def test_moving_to_a_free_time_updates_the_same_booking(self, db, restaurant):
        venue, diner, booking_id = _booked(db, restaurant)

        result = tool_modify_reservation(
            db, venue, diner, reservation_id=booking_id, new_time="18:00"
        )

        assert result.get("success"), result
        assert result["reservation_id"] == booking_id
        assert result["time"] == "18:00"
        rows = _rows(db, diner)
        assert [r.status for r in rows] == ["confirmed"]
        assert rows[0].reservation_start.strftime("%H:%M") == "18:00"

    def test_moving_to_its_own_overlapping_slot_does_not_clash_with_itself(
        self, db, restaurant
    ):
        """Only one table: the booking must not be blocked by its own hold."""
        venue, diner, booking_id = _booked(db, restaurant, time="20:00")

        result = tool_modify_reservation(
            db, venue, diner, reservation_id=booking_id, new_time="20:15"
        )

        assert result.get("success"), result
        assert result["reservation_id"] == booking_id

    def test_a_full_slot_leaves_the_original_booking_untouched(self, db, restaurant):
        venue, other, _ = _booked(
            db, restaurant, phone="+34600000222", time="18:00", name="Otra Persona"
        )
        _, diner, booking_id = _booked(db, restaurant, time="13:00")

        result = tool_modify_reservation(
            db, venue, diner, reservation_id=booking_id, new_time="18:00"
        )

        assert "error" in result
        rows = _rows(db, diner)
        assert len(rows) == 1
        assert rows[0].status == "confirmed"
        assert rows[0].reservation_start.strftime("%H:%M") == "13:00"

    def test_changing_party_size_keeps_the_booking(self, db, restaurant):
        venue, diner, booking_id = _booked(db, restaurant)

        result = tool_modify_reservation(
            db, venue, diner, reservation_id=booking_id, new_party_size=4
        )

        assert result.get("success"), result
        assert result["party_size"] == 4
        assert [r.status for r in _rows(db, diner)] == ["confirmed"]

    def test_the_diners_name_survives_a_change(self, db, restaurant):
        venue, diner, booking_id = _booked(db, restaurant)

        tool_modify_reservation(
            db, venue, diner, reservation_id=booking_id, new_time="18:00"
        )

        assert db.get(Reservation, booking_id).user.full_name == "Laura Martínez"
