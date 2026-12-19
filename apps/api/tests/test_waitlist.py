from app.core.timezone import default_today


class TestWaitlistFlow:
    def test_diner_can_join_and_cancel_own_waitlist_entry(
        self, client, diner_headers, restaurant
    ):
        payload = {
            "restaurant_id": restaurant["id"],
            "requested_date": str(default_today()),
            "requested_time": "19:30",
            "party_size": 2,
            "notes": "Inside table if possible",
        }
        create_res = client.post("/waitlist", json=payload, headers=diner_headers)
        assert create_res.status_code == 201, create_res.text
        entry = create_res.json()
        assert entry["status"] == "waiting"

        cancel_res = client.patch(
            f"/waitlist/{entry['id']}",
            json={"status": "cancelled"},
            headers=diner_headers,
        )
        assert cancel_res.status_code == 200, cancel_res.text
        assert cancel_res.json()["status"] == "cancelled"

    def test_owner_can_convert_waitlist_to_confirmed_reservation(
        self, client, diner_headers, owner_headers, restaurant
    ):
        payload = {
            "restaurant_id": restaurant["id"],
            "requested_date": str(default_today()),
            "requested_time": "20:00",
            "party_size": 2,
            "notes": "Test customer",
        }
        create_res = client.post("/waitlist", json=payload, headers=diner_headers)
        assert create_res.status_code == 201, create_res.text
        entry_id = create_res.json()["id"]

        convert_res = client.post(
            f"/waitlist/{entry_id}/convert", headers=owner_headers
        )
        assert convert_res.status_code == 201, convert_res.text
        reservation = convert_res.json()
        assert reservation["restaurant_id"] == restaurant["id"]
        assert reservation["status"] == "confirmed"
        assert reservation["reservation_start"].startswith("20:00")

        list_res = client.get(
            f"/waitlist/restaurant/{restaurant['id']}", headers=owner_headers
        )
        assert list_res.status_code == 200, list_res.text
        converted = [e for e in list_res.json() if e["id"] == entry_id]
        assert len(converted) == 1
        assert converted[0]["status"] == "confirmed"

    def test_cannot_convert_cancelled_waitlist_entry(
        self, client, diner_headers, owner_headers, restaurant
    ):
        payload = {
            "restaurant_id": restaurant["id"],
            "requested_date": str(default_today()),
            "requested_time": "20:30",
            "party_size": 3,
        }
        create_res = client.post("/waitlist", json=payload, headers=diner_headers)
        assert create_res.status_code == 201, create_res.text
        entry_id = create_res.json()["id"]

        cancel_res = client.patch(
            f"/waitlist/{entry_id}",
            json={"status": "cancelled"},
            headers=diner_headers,
        )
        assert cancel_res.status_code == 200, cancel_res.text

        convert_res = client.post(
            f"/waitlist/{entry_id}/convert", headers=owner_headers
        )
        assert convert_res.status_code == 400, convert_res.text
        assert "Cannot convert an entry" in convert_res.text

    def test_mark_notified_succeeds_when_waitlist_email_fails(
        self, client, diner_headers, owner_headers, restaurant, monkeypatch
    ):
        payload = {
            "restaurant_id": restaurant["id"],
            "requested_date": str(default_today()),
            "requested_time": "21:00",
            "party_size": 2,
        }
        create_res = client.post("/waitlist", json=payload, headers=diner_headers)
        assert create_res.status_code == 201, create_res.text
        entry_id = create_res.json()["id"]

        def _raise_email_error(*args, **kwargs):
            raise RuntimeError("email transport unavailable")

        monkeypatch.setattr(
            "app.services.email_service.send_waitlist_slot_available",
            _raise_email_error,
        )

        notify_res = client.patch(
            f"/waitlist/{entry_id}",
            json={"status": "notified"},
            headers=owner_headers,
        )
        assert notify_res.status_code == 200, notify_res.text
        assert notify_res.json()["status"] == "notified"
