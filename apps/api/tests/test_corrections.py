from datetime import datetime, timedelta, timezone

from app.core.security import create_access_token


class TestCorrectionWorkflow:
    def _setup(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "correction.worker@example.com",
                "full_name": "Correction Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        staff_token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        staff_id = add.json()["id"]
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=staff_headers,
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
            json={},
            headers=staff_headers,
        )
        shifts = client.get(
            f"/restaurants/{restaurant_id}/shifts", headers=owner_headers
        )
        shift_id = shifts.json()[0]["id"]
        return restaurant_id, shift_id, staff_id, staff_headers

    def test_manager_can_propose_correction(self, client, owner_headers, restaurant):
        restaurant_id, shift_id, staff_id, _ = self._setup(
            client, owner_headers, restaurant
        )
        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        res = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={
                "field_name": "clock_in",
                "new_value": new_time,
                "reason": "Employee forgot",
            },
            headers=owner_headers,
        )
        assert res.status_code == 201, res.text
        data = res.json()
        assert data["status"] == "pending"
        assert data["field_name"] == "clock_in"

    def test_employee_can_approve_correction(self, client, owner_headers, restaurant):
        restaurant_id, shift_id, staff_id, staff_headers = self._setup(
            client, owner_headers, restaurant
        )
        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        propose = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={"field_name": "clock_in", "new_value": new_time, "reason": "Forgot"},
            headers=owner_headers,
        )
        correction_id = propose.json()["id"]
        approve = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
            headers=staff_headers,
        )
        assert approve.status_code == 200, approve.text
        assert approve.json()["status"] == "approved"

    def test_employee_can_reject_correction(self, client, owner_headers, restaurant):
        restaurant_id, shift_id, staff_id, staff_headers = self._setup(
            client, owner_headers, restaurant
        )
        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        propose = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={"field_name": "clock_in", "new_value": new_time, "reason": "Forgot"},
            headers=owner_headers,
        )
        correction_id = propose.json()["id"]
        reject = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/reject",
            headers=staff_headers,
        )
        assert reject.status_code == 200, reject.text
        assert reject.json()["status"] == "rejected"

    def test_third_party_cannot_approve_correction(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, shift_id, staff_id, _ = self._setup(
            client, owner_headers, restaurant
        )
        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        propose = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={"field_name": "clock_in", "new_value": new_time, "reason": "Test"},
            headers=owner_headers,
        )
        correction_id = propose.json()["id"]
        other = client.post(
            "/auth/register",
            json={
                "email": "intruder@example.com",
                "password": "TestPass123!",
                "full_name": "Intruder",
                "role": "diner",
            },
        )
        other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
        res = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
            headers=other_headers,
        )
        assert res.status_code == 403, res.text


class TestRestaurantWideCorrections:
    def _make_correction(self, client, owner_headers, restaurant):
        """Helper: create a staff member, clock in/out, and propose a correction. Returns (restaurant_id, correction_id)."""
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "rw.worker@example.com",
                "full_name": "RW Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        staff_token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        staff_id = add.json()["id"]
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=staff_headers,
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
            json={},
            headers=staff_headers,
        )
        shifts = client.get(
            f"/restaurants/{restaurant_id}/shifts", headers=owner_headers
        )
        shift_id = shifts.json()[0]["id"]

        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        propose = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={
                "field_name": "clock_in",
                "new_value": new_time,
                "reason": "Test correction",
            },
            headers=owner_headers,
        )
        assert propose.status_code == 201, propose.text
        return restaurant_id, propose.json()["id"]

    def test_manager_can_list_all_restaurant_corrections(
        self, client, owner_headers, restaurant
    ):
        """Manager sees all corrections across all shifts."""
        restaurant_id, _ = self._make_correction(client, owner_headers, restaurant)
        res = client.get(
            f"/restaurants/{restaurant_id}/corrections",
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        assert isinstance(res.json(), list)
        assert len(res.json()) >= 1

    def test_manager_can_filter_by_status_pending(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, _ = self._make_correction(client, owner_headers, restaurant)
        res = client.get(
            f"/restaurants/{restaurant_id}/corrections?status=pending",
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        for item in res.json():
            assert item["status"] == "pending"

    def test_non_manager_cannot_list_corrections(
        self, client, owner_headers, restaurant, diner_headers
    ):
        """Regular diners (not staff) cannot access the restaurant-wide corrections list."""
        restaurant_id = restaurant["id"]
        res = client.get(
            f"/restaurants/{restaurant_id}/corrections",
            headers=diner_headers,
        )
        assert res.status_code in (403, 401), res.text

    def test_unauthenticated_cannot_list_corrections(
        self, client, owner_headers, restaurant
    ):
        """Unauthenticated requests are rejected."""
        restaurant_id = restaurant["id"]
        res = client.get(f"/restaurants/{restaurant_id}/corrections")
        assert res.status_code in (403, 401), res.text


class TestManagerApproveReject:
    def _setup(self, client, owner_headers, restaurant):
        """Helper: register a staff worker, clock in/out, propose a correction. Returns (restaurant_id, correction_id, staff_headers)."""
        from datetime import datetime, timedelta, timezone

        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "mar.worker@example.com",
                "full_name": "MAR Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        assert add.status_code == 201, add.text
        staff_token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        staff_id = add.json()["id"]

        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=staff_headers,
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
            json={},
            headers=staff_headers,
        )

        shifts = client.get(
            f"/restaurants/{restaurant_id}/shifts", headers=owner_headers
        )
        shift_id = shifts.json()[0]["id"]

        new_time = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        propose = client.post(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
            json={
                "field_name": "clock_in",
                "new_value": new_time,
                "reason": "Manager test",
            },
            headers=owner_headers,
        )
        assert propose.status_code == 201, propose.text
        correction_id = propose.json()["id"]
        return restaurant_id, correction_id, staff_headers

    def test_manager_can_approve_any_correction(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, correction_id, _ = self._setup(client, owner_headers, restaurant)
        res = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
            headers=owner_headers,
        )
        assert res.status_code in (200, 204), res.text

    def test_manager_can_reject_any_correction(self, client, owner_headers, restaurant):
        restaurant_id, correction_id, _ = self._setup(client, owner_headers, restaurant)
        res = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/reject",
            json={"reason": "Información incorrecta"},
            headers=owner_headers,
        )
        assert res.status_code in (200, 204), res.text

    def test_employee_can_still_approve_own_correction(
        self, client, owner_headers, restaurant
    ):
        """Regression: the employee can still approve their own correction."""
        restaurant_id, correction_id, staff_headers = self._setup(
            client, owner_headers, restaurant
        )
        res = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
            headers=staff_headers,
        )
        assert res.status_code in (200, 204), res.text

    def test_third_party_still_cannot_approve(self, client, owner_headers, restaurant):
        """Regression: an unrelated user still gets 403."""
        restaurant_id, correction_id, _ = self._setup(client, owner_headers, restaurant)
        other = client.post(
            "/auth/register",
            json={
                "email": "mar.intruder@example.com",
                "password": "TestPass123!",
                "full_name": "MAR Intruder",
                "role": "diner",
            },
        )
        other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
        res = client.post(
            f"/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
            headers=other_headers,
        )
        assert res.status_code == 403, res.text
