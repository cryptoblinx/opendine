"""A booking that runs into or past midnight still holds its table.

The restaurant fixture has one table for 1-8 people, so a second booking that
overlaps the first must be refused.
"""

from datetime import timedelta

from app.core.timezone import default_today


def _set_hours(client, owner_headers, restaurant_id, opens, closes):
    res = client.put(
        f"/restaurants/{restaurant_id}/hours",
        json=[
            {
                "day_of_week": i,
                "opens_at": opens,
                "closes_at": closes,
                "is_closed": False,
            }
            for i in range(7)
        ],
        headers=owner_headers,
    )
    assert res.status_code == 200, res.text


def _book(client, diner_headers, restaurant_id, day, start):
    return client.post(
        "/reservations",
        json={
            "restaurant_id": restaurant_id,
            "party_size": 4,
            "reservation_date": day,
            "reservation_start": start,
        },
        headers=diner_headers,
    )


def test_a_booking_that_ends_at_midnight_blocks_an_earlier_overlap(
    client, owner_headers, diner_headers, restaurant
):
    rid = restaurant["id"]
    day = (default_today() + timedelta(days=11)).isoformat()
    _set_hours(client, owner_headers, rid, "20:00", "00:00")

    first = _book(client, diner_headers, rid, day, "22:00")  # ends 00:00
    assert first.status_code == 201, first.text

    second = _book(client, diner_headers, rid, day, "21:00")  # 21:00-23:00
    assert second.status_code == 409, second.text


def test_two_bookings_that_only_touch_both_fit(
    client, owner_headers, diner_headers, restaurant
):
    """Positive control: the midnight rule must not block more than it should."""
    rid = restaurant["id"]
    day = (default_today() + timedelta(days=12)).isoformat()
    _set_hours(client, owner_headers, rid, "20:00", "00:00")

    late = _book(client, diner_headers, rid, day, "22:00")  # 22:00-00:00
    assert late.status_code == 201, late.text

    early = _book(client, diner_headers, rid, day, "20:00")  # 20:00-22:00
    assert early.status_code == 201, early.text


def test_every_time_offered_before_midnight_can_be_booked(
    client, owner_headers, diner_headers, restaurant
):
    """Fallo 19: with a 03:00 close the page offered 00:30, and booking it failed."""
    rid = restaurant["id"]
    day = (default_today() + timedelta(days=16)).isoformat()
    _set_hours(client, owner_headers, rid, "20:00", "03:00")

    res = client.get(
        "/availability",
        params={"restaurant_id": rid, "date": day, "party_size": 4},
    )
    assert res.status_code == 200, res.text
    times = [s["time"] for s in res.json()["slots"]]

    assert times, "nothing offered"
    assert all("20:00" <= t <= "23:59" for t in times), times
    last = _book(client, diner_headers, rid, day, times[-1])
    assert last.status_code == 201, last.text
