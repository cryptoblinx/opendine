"""
Tests for reservation CRUD: create, list, cancel, access control.
"""

from datetime import date, timedelta


def future_date(days: int = 7) -> str:
    """Return an ISO date string N days from now."""
    return (date.today() + timedelta(days=days)).isoformat()


class TestMyReservations:
    def test_empty_for_new_user(self, client, diner_headers):
        res = client.get("/reservations/me", headers=diner_headers)
        assert res.status_code == 200
        assert res.json() == []

    def test_requires_auth(self, client):
        res = client.get("/reservations/me")
        assert res.status_code in (401, 403)


class TestCreateReservation:
    def test_create_reservation_success(self, client, diner_headers, restaurant):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["restaurant_id"] == restaurant["id"]
        assert body["party_size"] == 2
        assert body["status"] == "confirmed"
        assert body["table_id"] is not None

    def test_create_adds_to_my_reservations(self, client, diner_headers, restaurant):
        client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(8),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        res = client.get("/reservations/me", headers=diner_headers)
        assert res.status_code == 200
        assert len(res.json()) == 1

    def test_create_requires_auth(self, client, restaurant):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
        )
        assert res.status_code in (401, 403)

    def test_create_past_date_returns_422(self, client, diner_headers, restaurant):
        # Use a clearly-past date. The server validates against Europe/Madrid;
        # `date.today() - 1` is tz-fragile when the test host runs in a timezone
        # ahead of Madrid (yesterday-local can equal today-Madrid near midnight).
        past_date = (date.today() - timedelta(days=3)).isoformat()
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": past_date,
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 422

    def test_create_invalid_party_size_returns_422(
        self, client, diner_headers, restaurant
    ):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 25,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 422

    def test_create_nonexistent_restaurant_returns_404(self, client, diner_headers):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": "00000000-0000-0000-0000-000000000000",
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 404

    def test_create_outside_hours_returns_400(self, client, diner_headers, restaurant):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "03:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 400

    def test_create_succeeds_when_confirmation_email_fails(
        self, client, diner_headers, restaurant, monkeypatch
    ):
        def _raise_email_error(*args, **kwargs):
            raise RuntimeError("email transport unavailable")

        monkeypatch.setattr(
            "app.services.email_service.send_reservation_confirmation",
            _raise_email_error,
        )

        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 201, res.text


class TestCancelReservation:
    def _make_reservation(self, client, headers, restaurant):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(14),
                "reservation_start": "13:00",
            },
            headers=headers,
        )
        assert res.status_code == 201, res.text
        return res.json()

    def test_owner_can_cancel(self, client, diner_headers, restaurant):
        reservation = self._make_reservation(client, diner_headers, restaurant)
        res = client.patch(
            f"/reservations/{reservation['id']}",
            json={"status": "cancelled"},
            headers=diner_headers,
        )
        assert res.status_code == 200
        assert res.json()["status"] == "cancelled"

    def test_diner_cannot_confirm(self, client, diner_headers, restaurant):
        reservation = self._make_reservation(client, diner_headers, restaurant)
        res = client.patch(
            f"/reservations/{reservation['id']}",
            json={"status": "completed"},
            headers=diner_headers,
        )
        assert res.status_code in (401, 403)

    def test_another_user_cannot_cancel(
        self, client, diner_headers, owner_headers, restaurant
    ):
        reservation = self._make_reservation(client, diner_headers, restaurant)
        second = client.post(
            "/auth/register",
            json={
                "email": "second@example.com",
                "password": "TestPass123!",
                "full_name": "Second User",
                "role": "diner",
            },
        )
        second_headers = {"Authorization": f"Bearer {second.json()['access_token']}"}
        res = client.patch(
            f"/reservations/{reservation['id']}",
            json={"status": "cancelled"},
            headers=second_headers,
        )
        assert res.status_code in (401, 403)

    def test_cancel_succeeds_when_cancellation_email_fails(
        self, client, diner_headers, restaurant, monkeypatch
    ):
        def _raise_email_error(*args, **kwargs):
            raise RuntimeError("email transport unavailable")

        monkeypatch.setattr(
            "app.services.email_service.send_reservation_cancellation",
            _raise_email_error,
        )

        reservation = self._make_reservation(client, diner_headers, restaurant)
        res = client.patch(
            f"/reservations/{reservation['id']}",
            json={"status": "cancelled"},
            headers=diner_headers,
        )
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "cancelled"

    def test_update_succeeds_when_update_email_fails(
        self, client, diner_headers, restaurant, monkeypatch
    ):
        def _raise_email_error(*args, **kwargs):
            raise RuntimeError("email transport unavailable")

        monkeypatch.setattr(
            "app.services.email_service.send_reservation_update",
            _raise_email_error,
        )

        reservation = self._make_reservation(client, diner_headers, restaurant)
        res = client.patch(
            f"/reservations/{reservation['id']}",
            json={"notes": "Updated notes"},
            headers=diner_headers,
        )
        assert res.status_code == 200, res.text
        assert res.json()["notes"] == "Updated notes"


class TestGetReservation:
    def test_owner_can_get_own_reservation(self, client, diner_headers, restaurant):
        reservation = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(5),
                "reservation_start": "19:00",
            },
            headers=diner_headers,
        ).json()
        res = client.get(f"/reservations/{reservation['id']}", headers=diner_headers)
        assert res.status_code == 200
        assert res.json()["id"] == reservation["id"]

    def test_get_nonexistent_returns_404(self, client, diner_headers):
        res = client.get(
            "/reservations/00000000-0000-0000-0000-000000000000",
            headers=diner_headers,
        )
        assert res.status_code == 404


class TestReservationOverlapProtection:
    def test_adjacent_slot_is_allowed(self, client, diner_headers, restaurant):
        first = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(10),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert first.status_code == 201, first.text

        second = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(10),
                "reservation_start": "15:30",
            },
            headers=diner_headers,
        )
        assert second.status_code == 201, second.text

    def test_overlapping_slot_is_blocked(self, client, diner_headers, restaurant):
        first = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(11),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert first.status_code == 201, first.text

        overlap = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(11),
                "reservation_start": "15:00",
            },
            headers=diner_headers,
        )
        assert overlap.status_code == 409
        assert "waitlist" in overlap.json()["detail"].lower()

    def test_cancelled_reservation_frees_slot(self, client, diner_headers, restaurant):
        created = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(12),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert created.status_code == 201, created.text
        reservation_id = created.json()["id"]

        cancelled = client.patch(
            f"/reservations/{reservation_id}",
            json={"status": "cancelled"},
            headers=diner_headers,
        )
        assert cancelled.status_code == 200

        recreated = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(12),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert recreated.status_code == 201, recreated.text
