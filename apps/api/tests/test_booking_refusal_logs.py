"""Every refused booking leaves one log line saying why, and nothing personal.

Production once refused four bookings with a 400, and the access log could not
say for which restaurant or why. Two of the reasons share one public message
on purpose ("not accepting reservations"), so a diner never learns a
restaurant's internal status: the log is where the real reason goes. It records
the restaurant, the date and time, the party size and the channel, never the
guest or what they wrote.
"""

import logging
from datetime import timedelta

from fastapi import HTTPException

from app.core.security import hash_password
from app.core.timezone import default_today
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.reservation import ReservationCreate
from app.services.reservation import create_reservation

DAY = default_today() + timedelta(days=2)
NOTE = "Alergia al marisco; avisad a Lucía en el 600111222"
SERVICE_LOGGER = "app.services.reservation"


def _diner(db) -> User:
    user = User(
        email="lucia.comensal@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Lucía Comensal",
        role="diner",
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _attempt(db, restaurant_id: str, *, day=DAY, start="20:00", party=2):
    """Try to book. Returns the refusal, or None when the booking went through."""
    payload = ReservationCreate(
        restaurant_id=restaurant_id,
        party_size=party,
        reservation_date=day,
        reservation_start=start,
        notes=NOTE,
        special_requests=NOTE,
    )
    try:
        create_reservation(db, payload, _diner(db), source="web")
    except HTTPException as exc:
        return exc
    return None


def _refusal_lines(caplog) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if r.name == SERVICE_LOGGER
        and r.levelno == logging.WARNING
        and r.getMessage().startswith("booking refused")
    ]


def _venue(db, restaurant) -> Restaurant:
    return db.get(Restaurant, restaurant["id"])


def test_an_unapproved_restaurant_is_logged_as_not_approved(db, restaurant, caplog):
    venue = _venue(db, restaurant)
    venue.approval_status = "suspended"
    db.commit()

    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        refusal = _attempt(db, venue.id)

    assert refusal.status_code == 400
    [line] = _refusal_lines(caplog)
    assert "reason=not_approved(suspended)" in line
    assert f"slug={venue.slug}" in line


def test_a_time_outside_opening_hours_is_logged_with_the_availability_reason(
    db, restaurant, caplog
):
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        refusal = _attempt(db, restaurant["id"], start="23:30")

    assert refusal.status_code == 400
    [line] = _refusal_lines(caplog)
    assert "reason=unavailable" in line
    assert "outside restaurant opening hours" in line


def test_a_past_date_is_logged(db, restaurant, caplog):
    # The request schema refuses past dates by the server's UTC date; the
    # service checks Madrid's. Between Madrid's midnight and UTC's, a date can
    # pass the first and fail the second, so build the payload unvalidated.
    payload = ReservationCreate.model_construct(
        restaurant_id=restaurant["id"],
        party_size=2,
        reservation_date=default_today() - timedelta(days=1),
        reservation_start="20:00",
        source=None,
        notes=NOTE,
        special_requests=None,
    )

    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        try:
            create_reservation(db, payload, _diner(db), source="web")
            refusal = None
        except HTTPException as exc:
            refusal = exc

    assert refusal.status_code == 422
    [line] = _refusal_lines(caplog)
    assert "reason=past_date" in line


def test_an_unknown_restaurant_is_logged(db, caplog):
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        refusal = _attempt(db, "no-such-restaurant")

    assert refusal.status_code == 404
    [line] = _refusal_lines(caplog)
    assert "reason=restaurant_not_found" in line
    assert "restaurant=no-such-restaurant" in line


def test_the_line_says_when_and_how_many_but_nothing_about_the_guest(
    db, restaurant, caplog
):
    venue = _venue(db, restaurant)
    venue.approval_status = "suspended"
    db.commit()

    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        _attempt(db, venue.id, start="20:00", party=4)

    [line] = _refusal_lines(caplog)
    for part in (f"date={DAY.isoformat()}", "start=20:00", "party=4", "source=web"):
        assert part in line
    for personal in ("Lucía", "lucia.comensal@example.com", "600111222", "marisco"):
        assert personal not in line


def test_a_booking_that_goes_through_logs_no_refusal(db, restaurant, caplog):
    with caplog.at_level(logging.WARNING, logger=SERVICE_LOGGER):
        refusal = _attempt(db, restaurant["id"])

    assert refusal is None
    assert _refusal_lines(caplog) == []
