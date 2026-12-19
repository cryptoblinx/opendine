"""The booking list can be narrowed to a date range.

The dashboard's calendar shows one month, but the list endpoint only knew
single days, so the calendar asked for the newest 200 bookings and kept that
month's: for a busy restaurant, older months looked empty. `date_from` and
`date_to` (both inclusive, both optional) let it ask for exactly one month.
"""

from datetime import date, time

from app.models.reservation import Reservation

DATES = [
    date(2026, 8, 31),
    date(2026, 9, 1),
    date(2026, 9, 15),
    date(2026, 9, 30),
    date(2026, 10, 1),
]


def _seed(client, db, owner_headers, restaurant) -> None:
    owner_id = client.get("/auth/me", headers=owner_headers).json()["id"]
    for day in DATES:
        db.add(
            Reservation(
                restaurant_id=restaurant["id"],
                user_id=owner_id,
                party_size=2,
                reservation_date=day,
                reservation_start=time(20, 0),
                reservation_end=time(21, 30),
                status="confirmed",
                source="web",
            )
        )
    db.commit()


def _dates(res) -> list[str]:
    assert res.status_code == 200, res.text
    return sorted(r["reservation_date"] for r in res.json()["items"])


def test_a_month_range_returns_that_month_only_bounds_included(
    client, db, owner_headers, restaurant
):
    _seed(client, db, owner_headers, restaurant)

    res = client.get(
        f"/reservations/restaurant/{restaurant['id']}",
        params={"date_from": "2026-09-01", "date_to": "2026-09-30"},
        headers=owner_headers,
    )

    assert _dates(res) == ["2026-09-01", "2026-09-15", "2026-09-30"]


def test_either_bound_works_alone(client, db, owner_headers, restaurant):
    _seed(client, db, owner_headers, restaurant)
    url = f"/reservations/restaurant/{restaurant['id']}"

    from_only = client.get(
        url, params={"date_from": "2026-09-30"}, headers=owner_headers
    )
    to_only = client.get(url, params={"date_to": "2026-09-01"}, headers=owner_headers)

    assert _dates(from_only) == ["2026-09-30", "2026-10-01"]
    assert _dates(to_only) == ["2026-08-31", "2026-09-01"]


def test_without_a_range_every_booking_is_listed_as_before(
    client, db, owner_headers, restaurant
):
    _seed(client, db, owner_headers, restaurant)

    res = client.get(
        f"/reservations/restaurant/{restaurant['id']}", headers=owner_headers
    )

    assert _dates(res) == [d.isoformat() for d in DATES]


def test_a_range_is_paged_like_any_other_list(client, db, owner_headers, restaurant):
    _seed(client, db, owner_headers, restaurant)

    res = client.get(
        f"/reservations/restaurant/{restaurant['id']}",
        params={"date_from": "2026-09-01", "date_to": "2026-09-30", "size": 2},
        headers=owner_headers,
    )

    assert res.json()["total"] == 3
    assert res.json()["pages"] == 2
