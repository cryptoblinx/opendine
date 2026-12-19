"""The diner may choose terrace or inside, if the restaurant lets them.

Off by default. When on, the booking page lists the zones the restaurant's
active tables have, availability counts only that zone's tables, the booking
gets a table there, and the host board sees what was asked for. "No
preference" (no zone) keeps today's behaviour: any free table that fits.

The restaurant fixture has one table, "Table 1", for 1-8 people and no zone.
"""

from datetime import date, timedelta

import pytest

from app.core.timezone import default_today
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services.concierge_tools import (
    tool_check_availability,
    tool_create_reservation,
)


def _day(offset: int) -> str:
    return (default_today() + timedelta(days=offset)).isoformat()


def _terrace_table(client, owner_headers, rid) -> str:
    res = client.post(
        f"/restaurants/{rid}/tables",
        json={
            "name": "Terraza 1",
            "min_capacity": 1,
            "max_capacity": 8,
            "zone": "terrace",
        },
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _set_choice(client, owner_headers, rid, on: bool):
    res = client.patch(
        f"/restaurants/{rid}", json={"diner_zone_choice": on}, headers=owner_headers
    )
    assert res.status_code == 200, res.text
    assert res.json()["diner_zone_choice"] is on


def _book(client, diner_headers, rid, day, zone=None, start="14:00"):
    body = {
        "restaurant_id": rid,
        "party_size": 2,
        "reservation_date": day,
        "reservation_start": start,
    }
    if zone:
        body["zone"] = zone
    return client.post("/reservations", json=body, headers=diner_headers)


def _free_times(client, rid, day, zone=None):
    params = {"restaurant_id": rid, "date": day, "party_size": 2}
    if zone:
        params["zone"] = zone
    res = client.get("/availability", params=params)
    assert res.status_code == 200, res.text
    return {s["time"] for s in res.json()["slots"] if s["available"]}


def test_it_is_off_by_default_and_a_zone_is_then_ignored(
    client, owner_headers, diner_headers, restaurant
):
    rid = restaurant["id"]
    _terrace_table(client, owner_headers, rid)

    public = client.get(f"/restaurants/slug/{restaurant['slug']}").json()
    assert public["diner_zone_choice"] is False
    assert public["diner_zones"] == []

    booked = _book(client, diner_headers, rid, _day(20), zone="terrace")
    assert booked.status_code == 201, booked.text
    assert booked.json()["requested_zone"] is None


def test_the_booking_page_lists_only_the_zones_the_tables_have(
    client, owner_headers, restaurant
):
    rid = restaurant["id"]
    _terrace_table(client, owner_headers, rid)
    _set_choice(client, owner_headers, rid, True)

    public = client.get(f"/restaurants/slug/{restaurant['slug']}").json()

    assert public["diner_zone_choice"] is True
    assert public["diner_zones"] == ["terrace"]  # "Table 1" has no zone


def test_a_terrace_booking_gets_a_terrace_table_and_the_board_sees_it(
    client, owner_headers, diner_headers, restaurant
):
    rid = restaurant["id"]
    terrace = _terrace_table(client, owner_headers, rid)
    _set_choice(client, owner_headers, rid, True)

    booked = _book(client, diner_headers, rid, _day(21), zone="terrace")

    assert booked.status_code == 201, booked.text
    assert booked.json()["table_id"] == terrace
    assert booked.json()["requested_zone"] == "terrace"


def test_a_full_terrace_is_full_even_with_free_tables_inside(
    client, owner_headers, diner_headers, restaurant
):
    rid = restaurant["id"]
    _terrace_table(client, owner_headers, rid)
    _set_choice(client, owner_headers, rid, True)
    day = _day(22)
    assert _book(client, diner_headers, rid, day, zone="terrace").status_code == 201

    assert "14:00" not in _free_times(client, rid, day, zone="terrace")
    assert "14:00" in _free_times(client, rid, day)  # no preference: Table 1
    assert _book(client, diner_headers, rid, day, zone="terrace").status_code == 409
    no_preference = _book(client, diner_headers, rid, day)
    assert no_preference.status_code == 201, no_preference.text
    assert no_preference.json()["requested_zone"] is None


def test_a_zone_the_product_does_not_know_is_refused(client, diner_headers, restaurant):
    res = _book(client, diner_headers, restaurant["id"], _day(23), zone="roof")

    assert res.status_code == 422, res.text


@pytest.fixture
def whatsapp_diner(db):
    user = User(
        email="zone.whatsapp@example.com",
        hashed_password="x",
        full_name="Ana",
        role="diner",
    )
    db.add(user)
    db.commit()
    return user


def test_the_whatsapp_concierge_books_the_zone_asked_for(
    client, db, owner_headers, restaurant, whatsapp_diner
):
    rid = restaurant["id"]
    terrace = _terrace_table(client, owner_headers, rid)
    _set_choice(client, owner_headers, rid, True)
    venue = db.get(Restaurant, rid)
    db.refresh(venue)
    day = _day(24)

    free = tool_check_availability(db, venue, day, 2, zone="terrace")
    assert free["available"] is True
    booked = tool_create_reservation(
        db,
        venue,
        whatsapp_diner,
        date_str=day,
        time_str="14:00",
        party_size=2,
        guest_name="Ana",
        customer_confirmed=True,
        zone="terrace",
    )

    assert booked.get("success"), booked
    from app.models.reservation import Reservation

    reservation = db.get(Reservation, booked["reservation_id"])
    assert reservation.table_id == terrace
    assert reservation.requested_zone == "terrace"
    assert date.fromisoformat(day) == reservation.reservation_date


def test_the_concierge_is_told_about_zones_only_when_they_are_offered(
    client, db, owner_headers, restaurant
):
    from app.services.concierge_service import build_system_prompt

    rid = restaurant["id"]
    _terrace_table(client, owner_headers, rid)
    venue = db.get(Restaurant, rid)
    db.refresh(venue)
    assert "Seating zones" not in build_system_prompt(venue, db)

    _set_choice(client, owner_headers, rid, True)
    db.refresh(venue)
    assert "choose**: terrace (1-8 people)." in build_system_prompt(venue, db)


def test_the_host_board_shows_the_zone_the_diner_asked_for(
    client, owner_headers, diner_headers, restaurant
):
    rid = restaurant["id"]
    _terrace_table(client, owner_headers, rid)
    _set_choice(client, owner_headers, rid, True)
    day = _day(25)
    assert _book(client, diner_headers, rid, day, zone="terrace").status_code == 201

    board = client.get(
        f"/restaurants/{rid}/host-board", params={"date": day}, headers=owner_headers
    )

    assert board.status_code == 200, board.text
    assert [r["requested_zone"] for r in board.json()["reservations"]] == ["terrace"]


def _table(client, owner_headers, rid, name, zone, low, high):
    res = client.post(
        f"/restaurants/{rid}/tables",
        json={"name": name, "min_capacity": low, "max_capacity": high, "zone": zone},
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text


def _offered_zones(client, rid, party_size):
    res = client.get(
        "/availability",
        params={"restaurant_id": rid, "date": _day(26), "party_size": party_size},
    )
    assert res.status_code == 200, res.text
    return res.json()["zones"]


def test_only_zones_with_a_table_for_the_group_are_offered(
    client, owner_headers, restaurant
):
    """A restaurant's terrace starts at 4 people: a couple must not be offered it."""
    rid = restaurant["id"]
    _table(client, owner_headers, rid, "Terraza 1", "terrace", 4, 6)
    _table(client, owner_headers, rid, "Barra 1", "bar", 1, 2)

    assert _offered_zones(client, rid, 2) == []  # off by default
    _set_choice(client, owner_headers, rid, True)

    assert _offered_zones(client, rid, 2) == ["bar"]
    assert _offered_zones(client, rid, 5) == ["terrace"]
    assert _offered_zones(client, rid, 9) == []  # only Table 1, which has no zone


def test_the_concierge_is_told_each_zones_group_sizes(
    client, db, owner_headers, restaurant
):
    from app.services.concierge_service import build_system_prompt

    rid = restaurant["id"]
    _table(client, owner_headers, rid, "Terraza 1", "terrace", 4, 6)
    _table(client, owner_headers, rid, "Terraza 2", "terrace", 6, 8)
    _set_choice(client, owner_headers, rid, True)
    venue = db.get(Restaurant, rid)
    db.refresh(venue)

    assert "terrace (4-8 people)" in build_system_prompt(venue, db)
