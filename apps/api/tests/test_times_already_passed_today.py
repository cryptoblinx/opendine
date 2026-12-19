"""A time that has already passed today can't be booked, except by the restaurant's staff.

Once nothing compared today's times with the clock. At 18:05 the booking page
still offered 13:00 and the API booked it: availability listed every slot of
the day, and create_reservation refused only past *dates*. The rule now:

- availability never offers a slot that has already started in Madrid;
- a booking for one is refused on every channel a diner or an agent uses
  (booking page, app, agent API, WhatsApp concierge and its changes);
- the restaurant's own staff (owner, manager, platform admin) can still record
  one: a walk-in seated at 20:07 goes in as 20:00, and a waitlist entry can be
  seated a little after its time.

Who counts as staff comes from the login's access to the restaurant, never from
the "source" a request claims: any diner can send source="walk_in".
"""

import logging
from datetime import date, datetime, time, timedelta, timezone

import pytest
from fastapi import HTTPException

import app.services.group_service as group_service
from app.core.security import hash_password
from app.core.timezone import DEFAULT_TZ, default_today
from app.models.group import RestaurantGroup
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.reservation import ReservationCreate
from app.services.availability import slot_has_started
from app.services.reservation import create_reservation, reschedule_reservation
from tests.hiring import hire

# A fixed day, never the real one: the clock is pinned to it in every test, so
# a run that crosses midnight still books "today" on the same day it checks.
TODAY = date(2026, 11, 28)
NOW = "18:05"


@pytest.fixture()
def madrid_clock(madrid_clock):
    """conftest's clock, always on this file's TODAY."""
    return lambda hh_mm: madrid_clock(hh_mm, day=TODAY)


def _available_times(client, restaurant_id: str, day) -> list[str]:
    res = client.get(
        "/availability",
        params={
            "restaurant_id": restaurant_id,
            "date": day.isoformat(),
            "party_size": 2,
        },
    )
    assert res.status_code == 200, res.text
    return [s["time"] for s in res.json()["slots"] if s["available"]]


def _book(
    client, headers: dict, restaurant_id: str, start: str, *, source: str | None = None
):
    body = {
        "restaurant_id": restaurant_id,
        "party_size": 2,
        "reservation_date": TODAY.isoformat(),
        "reservation_start": start,
    }
    if source:
        body["source"] = source
    return client.post("/reservations", json=body, headers=headers)


def _diner(db) -> User:
    user = User(
        email="comensal.whatsapp@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Comensal WhatsApp",
        role="diner",
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def _payload(restaurant_id: str, start: str) -> ReservationCreate:
    return ReservationCreate(
        restaurant_id=restaurant_id,
        party_size=2,
        reservation_date=TODAY,
        reservation_start=start,
    )


def _set_hours(
    client, owner_headers: dict, restaurant_id: str, opens: str, closes: str
):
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


def _second_restaurant(client, owner_headers: dict) -> str:
    """Another restaurant of the same owner, open 10:00-22:00 with one table."""
    res = client.post(
        "/restaurants",
        json={
            "name": "El Segundo Local",
            "cuisine_type": "spanish",
            "price_range": 2,
            "address": "Test Street 2",
            "city": "Valencia",
            "postal_code": "46002",
            "tax_id": "B12345674",
        },
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    rid = res.json()["id"]
    _set_hours(client, owner_headers, rid, "10:00", "22:00")
    table = client.post(
        f"/restaurants/{rid}/tables",
        json={"name": "Table 1", "min_capacity": 1, "max_capacity": 8},
        headers=owner_headers,
    )
    assert table.status_code == 201, table.text
    return rid


def _group(db, *restaurant_ids: str) -> None:
    venues = [db.get(Restaurant, rid) for rid in restaurant_ids]
    group = RestaurantGroup(
        owner_id=venues[0].owner_id, name="Grupo de Prueba", slug="grupo-de-prueba"
    )
    db.add(group)
    db.flush()
    for venue in venues:
        venue.group_id = group.id
    db.commit()


def test_the_pinned_clock_stays_on_this_files_day_after_midnight(
    madrid_clock, monkeypatch
):
    # The suite started on TODAY and the wall clock has since passed midnight.
    import app.core.timezone as timezone_module

    next_morning = datetime.combine(
        TODAY + timedelta(days=1), time(0, 5), tzinfo=DEFAULT_TZ
    )
    monkeypatch.setattr(timezone_module, "_utc_now", lambda: next_morning)

    madrid_clock(NOW)

    assert default_today() == TODAY


class TestTheBookingPageOffers:
    def test_only_times_still_ahead_today(self, client, restaurant, madrid_clock):
        madrid_clock(NOW)

        times = _available_times(client, restaurant["id"], TODAY)

        assert "13:00" not in times
        assert "18:00" not in times  # started five minutes ago
        assert "18:15" in times

    def test_every_time_on_another_day(self, client, restaurant, madrid_clock):
        madrid_clock(NOW)

        times = _available_times(client, restaurant["id"], TODAY + timedelta(days=1))

        assert "13:00" in times

    def test_a_slot_is_offered_until_it_starts_and_gone_a_second_later(
        self, client, restaurant, madrid_clock
    ):
        madrid_clock("18:00")
        assert "18:00" in _available_times(client, restaurant["id"], TODAY)

        madrid_clock("18:00:01")
        assert "18:00" not in _available_times(client, restaurant["id"], TODAY)

    def test_a_service_past_midnight_keeps_its_late_starts_until_midnight(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        _set_hours(client, owner_headers, restaurant["id"], "20:00", "02:00")
        madrid_clock("23:30")

        times = _available_times(client, restaurant["id"], TODAY)

        assert "23:15" not in times
        assert "23:45" in times  # still tonight, ends after midnight
        # Arrivals after midnight are not offered: the
        # booking path refused them, so the page offered times nobody could book.
        assert "00:15" not in times


def test_a_clock_in_another_time_zone_reads_as_madrid_time():
    madrid_1830 = datetime.combine(TODAY, time(18, 30), tzinfo=DEFAULT_TZ)

    # The same instant, given in UTC: the 18:00 slot has still started.
    assert slot_has_started(TODAY, 18 * 60, madrid_1830.astimezone(timezone.utc))


class TestADiner:
    def test_cannot_book_a_time_that_has_passed(
        self, client, db, diner_headers, restaurant, madrid_clock
    ):
        madrid_clock(NOW)

        res = _book(client, diner_headers, restaurant["id"], "13:00")

        assert res.status_code == 422, res.text
        assert db.query(Reservation).count() == 0

    def test_books_a_time_still_ahead(
        self, client, diner_headers, restaurant, madrid_clock
    ):
        madrid_clock(NOW)

        res = _book(client, diner_headers, restaurant["id"], "18:15")

        assert res.status_code == 201, res.text

    def test_calling_it_a_walk_in_changes_nothing(
        self, client, diner_headers, restaurant, madrid_clock
    ):
        madrid_clock(NOW)

        res = _book(client, diner_headers, restaurant["id"], "13:00", source="walk_in")

        assert res.status_code == 422, res.text


class TestTheRestaurantsStaff:
    def test_the_owner_records_a_walk_in_already_seated(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        madrid_clock(NOW)

        res = _book(client, owner_headers, restaurant["id"], "18:00", source="walk_in")

        assert res.status_code == 201, res.text

    def test_a_manager_records_one_too(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        _, manager_headers = hire(
            client,
            owner_headers,
            restaurant["id"],
            email="encargada@example.com",
            full_name="Encargada",
            role="manager",
        )
        madrid_clock(NOW)

        res = _book(
            client, manager_headers, restaurant["id"], "18:00", source="walk_in"
        )

        assert res.status_code == 201, res.text

    def test_a_worker_without_the_panel_is_treated_as_a_diner(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        _, worker_headers = hire(
            client,
            owner_headers,
            restaurant["id"],
            email="camarero@example.com",
            full_name="Camarero",
            role="staff",
        )
        madrid_clock(NOW)

        res = _book(client, worker_headers, restaurant["id"], "18:00", source="walk_in")

        assert res.status_code == 422, res.text

    def test_a_removed_manager_is_treated_as_a_diner(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        staff_id, manager_headers = hire(
            client,
            owner_headers,
            restaurant["id"],
            email="exencargada@example.com",
            full_name="Ex Encargada",
            role="manager",
        )
        # A restaurant must keep one active manager, so hire the replacement first.
        hire(
            client,
            owner_headers,
            restaurant["id"],
            email="nueva.encargada@example.com",
            full_name="Nueva Encargada",
            role="manager",
        )
        removed = client.delete(
            f"/restaurants/{restaurant['id']}/staff/{staff_id}", headers=owner_headers
        )
        assert removed.status_code == 204, removed.text
        madrid_clock(NOW)

        res = _book(
            client, manager_headers, restaurant["id"], "18:00", source="walk_in"
        )

        assert res.status_code == 422, res.text

    def test_a_manager_of_another_restaurant_is_treated_as_a_diner(
        self, client, owner_headers, restaurant, madrid_clock
    ):
        other_id = _second_restaurant(client, owner_headers)
        _, manager_headers = hire(
            client,
            owner_headers,
            other_id,
            email="encargada.otro@example.com",
            full_name="Encargada del otro local",
            role="manager",
        )
        madrid_clock(NOW)

        res = _book(
            client, manager_headers, restaurant["id"], "18:00", source="walk_in"
        )

        assert res.status_code == 422, res.text

    def test_the_owner_seats_a_waitlist_entry_after_its_time(
        self, client, diner_headers, owner_headers, restaurant, madrid_clock
    ):
        madrid_clock(NOW)
        entry = client.post(
            "/waitlist",
            json={
                "restaurant_id": restaurant["id"],
                "requested_date": TODAY.isoformat(),
                "requested_time": "18:00",
                "party_size": 2,
            },
            headers=diner_headers,
        )
        assert entry.status_code == 201, entry.text

        res = client.post(
            f"/waitlist/{entry.json()['id']}/convert", headers=owner_headers
        )

        assert res.status_code == 201, res.text


class TestTheOtherChannels:
    """The agent API and the WhatsApp concierge book through the service with no staff exemption."""

    def test_an_agent_or_concierge_booking_is_refused(
        self, db, restaurant, madrid_clock
    ):
        madrid_clock(NOW)

        with pytest.raises(HTTPException) as refused:
            create_reservation(
                db, _payload(restaurant["id"], "13:00"), _diner(db), source="agent"
            )

        assert refused.value.status_code == 422

    def test_the_concierge_cannot_move_a_booking_to_a_time_that_has_passed(
        self, db, restaurant, madrid_clock
    ):
        madrid_clock(NOW)
        booking = create_reservation(
            db, _payload(restaurant["id"], "19:00"), _diner(db), source="whatsapp"
        )

        with pytest.raises(HTTPException) as refused:
            reschedule_reservation(db, booking, new_start="13:00")

        assert refused.value.status_code == 422
        db.refresh(booking)
        assert booking.reservation_start.strftime("%H:%M") == "19:00"

    def test_the_concierge_still_changes_the_party_of_a_booking_under_way(
        self, db, restaurant, madrid_clock
    ):
        madrid_clock("12:00")
        booking = create_reservation(
            db, _payload(restaurant["id"], "13:00"), _diner(db), source="whatsapp"
        )
        madrid_clock("13:20")

        changed = reschedule_reservation(db, booking, new_party_size=3)

        assert changed.party_size == 3


def test_the_refusal_is_logged_with_its_reason(
    client, diner_headers, restaurant, madrid_clock, caplog
):
    madrid_clock(NOW)

    with caplog.at_level(logging.WARNING, logger="app.services.reservation"):
        _book(client, diner_headers, restaurant["id"], "13:00")

    assert any("reason=past_time" in r.getMessage() for r in caplog.records)


class TestARestaurantInAGroup:
    """Group alternatives must not call each other without end.

    A restaurant with nothing available looks up its group's alternatives, which
    computes each sibling's availability. A sibling with nothing available used
    to look up ITS alternatives in turn, computing the first restaurant again,
    and so on: Python's recursion limit with 2 venues, effectively forever with
    3 or more. That needed every venue fully booked until past times were left
    out; then it was every evening after the last start, and any past date.
    """

    def test_a_late_lookup_computes_each_sibling_once(
        self, client, db, owner_headers, restaurant, madrid_clock, monkeypatch, caplog
    ):
        sibling_id = _second_restaurant(client, owner_headers)
        _group(db, restaurant["id"], sibling_id)
        computed: list[str] = []
        real_compute = group_service.compute_availability

        def counting_compute(session, venue, *args, **kwargs):
            computed.append(venue.id)
            return real_compute(session, venue, *args, **kwargs)

        monkeypatch.setattr(group_service, "compute_availability", counting_compute)
        madrid_clock("23:30")  # both venues' last start (20:30) has gone

        with caplog.at_level(logging.WARNING):
            res = client.get(
                "/availability",
                params={
                    "restaurant_id": restaurant["id"],
                    "date": TODAY.isoformat(),
                    "party_size": 2,
                },
            )

        assert res.status_code == 200, res.text
        assert res.json()["slots"] == []
        assert computed == [sibling_id]
        assert [
            r.getMessage() for r in caplog.records if r.name.startswith("app.")
        ] == []

    def test_a_sibling_with_tables_left_is_offered_instead(
        self, client, db, owner_headers, restaurant, madrid_clock
    ):
        sibling_id = _second_restaurant(client, owner_headers)
        _set_hours(client, owner_headers, sibling_id, "10:00", "00:00")
        _group(db, restaurant["id"], sibling_id)
        madrid_clock("20:55")  # this venue's last start (20:30) has gone

        res = client.get(
            "/availability",
            params={
                "restaurant_id": restaurant["id"],
                "date": TODAY.isoformat(),
                "party_size": 2,
            },
        )

        assert res.status_code == 200, res.text
        body = res.json()
        assert body["slots"] == []
        assert [
            (alt["restaurant_id"], alt["next_available"])
            for alt in body["group_alternatives"]
        ] == [(sibling_id, "21:00")]
