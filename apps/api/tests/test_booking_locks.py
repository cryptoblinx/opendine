"""Two requests must not book the same table at the same moment.

SQLite (the test database) ignores row locks, so two racing requests cannot be
reproduced here. These tests check that every booking asks Postgres for the
lock, which is what makes the second request wait and then see the first.
"""

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.timezone import default_today
from app.models.restaurant import Restaurant
from app.models.waitlist import WaitlistEntry


def _spy_on_get(monkeypatch) -> list:
    calls = []
    real_get = Session.get

    def get(self, entity, ident, **kwargs):
        calls.append((entity, kwargs.get("with_for_update")))
        return real_get(self, entity, ident, **kwargs)

    monkeypatch.setattr(Session, "get", get)
    return calls


def _locked(calls, entity) -> bool:
    return any(e is entity and lock for e, lock in calls)


def test_a_booking_locks_its_restaurant_while_it_picks_a_table(
    client, diner_headers, restaurant, monkeypatch
):
    calls = _spy_on_get(monkeypatch)

    res = client.post(
        "/reservations",
        json={
            "restaurant_id": restaurant["id"],
            "party_size": 2,
            "reservation_date": (default_today() + timedelta(days=13)).isoformat(),
            "reservation_start": "14:00",
        },
        headers=diner_headers,
    )

    assert res.status_code == 201, res.text
    assert _locked(calls, Restaurant)


def test_a_waitlist_entry_is_converted_once(
    client, diner_headers, owner_headers, restaurant, monkeypatch
):
    entry = client.post(
        "/waitlist",
        json={
            "restaurant_id": restaurant["id"],
            "requested_date": (default_today() + timedelta(days=14)).isoformat(),
            "requested_time": "14:00",
            "party_size": 2,
        },
        headers=diner_headers,
    )
    assert entry.status_code == 201, entry.text
    calls = _spy_on_get(monkeypatch)

    first = client.post(
        f"/waitlist/{entry.json()['id']}/convert", headers=owner_headers
    )
    second = client.post(
        f"/waitlist/{entry.json()['id']}/convert", headers=owner_headers
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 400, second.text
    assert _locked(calls, WaitlistEntry)
