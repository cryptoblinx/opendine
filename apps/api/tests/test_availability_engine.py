from datetime import time, timedelta

from app.core.timezone import default_today
from app.models.table import Table
from app.models.table_session import TableSession


def _future_iso(days: int = 7) -> str:
    return (default_today() + timedelta(days=days)).isoformat()


class TestAvailabilityEngineIntegration:
    def test_default_interval_uses_15_min_slots(
        self, client, owner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_iso(8)
        res = client.get(
            "/availability",
            params={"restaurant_id": rid, "date": target_date, "party_size": 2},
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert len(body["slots"]) > 1
        assert body["slots"][0]["time"] == "10:00"
        assert body["slots"][1]["time"] == "10:15"

    def test_configurable_interval_changes_slot_generation(
        self, client, owner_headers, restaurant
    ):
        rid = restaurant["id"]
        update = client.patch(
            f"/restaurants/{rid}",
            json={"slot_interval_minutes": 20},
            headers=owner_headers,
        )
        assert update.status_code == 200, update.text

        target_date = _future_iso(9)
        res = client.get(
            "/availability",
            params={"restaurant_id": rid, "date": target_date, "party_size": 2},
        )
        assert res.status_code == 200, res.text
        slots = res.json()["slots"]
        assert slots[0]["time"] == "10:00"
        assert slots[1]["time"] == "10:20"

    def test_best_fit_assignment_prefers_smallest_adequate_table(
        self, client, db, owner_headers, diner_headers, restaurant
    ):
        rid = restaurant["id"]
        add_small = client.post(
            f"/restaurants/{rid}/tables",
            json={
                "name": "Table 2p",
                "min_capacity": 1,
                "max_capacity": 2,
                "zone": "indoor",
            },
            headers=owner_headers,
        )
        assert add_small.status_code == 201, add_small.text
        small_table_id = add_small.json()["id"]

        create = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": _future_iso(10),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert create.status_code == 201, create.text
        assert create.json()["table_id"] == small_table_id

    def test_same_day_open_table_session_blocks_booking(
        self, client, db, diner_headers, restaurant, madrid_clock
    ):
        # Booking 14:00 today only makes sense before 14:00: after it, the
        # refusal is "that time has passed", not the open session.
        madrid_clock("12:00")
        rid = restaurant["id"]
        today = default_today()

        table = (
            db.query(Table)
            .filter(Table.restaurant_id == rid, Table.is_active.is_(True))
            .order_by(Table.created_at.asc())
            .first()
        )
        assert table is not None

        session = TableSession(
            restaurant_id=rid,
            table_id=table.id,
            session_date=today,
            session_start=time(13, 0),
            session_end=None,
            status="open",
        )
        db.add(session)
        db.commit()

        blocked = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": today.isoformat(),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert blocked.status_code == 409, blocked.text
        assert "waitlist" in blocked.text.lower()
