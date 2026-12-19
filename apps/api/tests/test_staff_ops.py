from datetime import datetime, timedelta, timezone

from app.core.security import create_access_token


class TestStaffOperations:
    def test_owner_can_create_and_list_staff(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        create_res = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "host.staff@example.com",
                "full_name": "Host Staff",
                "phone": "+34600111222",
                "role": "host",
            },
            headers=owner_headers,
        )
        assert create_res.status_code == 201, create_res.text
        created = create_res.json()
        assert created["role"] == "host"
        assert created["is_active"] is True
        assert created["user"]["email"] == "host.staff@example.com"

        list_res = client.get(
            f"/restaurants/{restaurant_id}/staff",
            headers=owner_headers,
        )
        assert list_res.status_code == 200, list_res.text
        assert any(s["id"] == created["id"] for s in list_res.json())

    def test_shift_overlap_is_blocked(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        staff_res = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "server.overlap@example.com",
                "full_name": "Server Overlap",
                "role": "server",
            },
            headers=owner_headers,
        )
        assert staff_res.status_code == 201, staff_res.text
        staff_id = staff_res.json()["id"]

        start = datetime(2026, 3, 11, 10, 0, tzinfo=timezone.utc)
        end = start + timedelta(hours=4)
        first_shift = client.post(
            f"/restaurants/{restaurant_id}/shifts",
            json={
                "staff_id": staff_id,
                "scheduled_start_at": start.isoformat(),
                "scheduled_end_at": end.isoformat(),
            },
            headers=owner_headers,
        )
        assert first_shift.status_code == 201, first_shift.text

        overlap_res = client.post(
            f"/restaurants/{restaurant_id}/shifts",
            json={
                "staff_id": staff_id,
                "scheduled_start_at": (start + timedelta(hours=3)).isoformat(),
                "scheduled_end_at": (end + timedelta(hours=2)).isoformat(),
            },
            headers=owner_headers,
        )
        assert overlap_res.status_code == 409, overlap_res.text
        assert "overlaps" in overlap_res.text

    def test_staff_member_can_clock_in_and_out(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add_staff = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "clock.staff@example.com",
                "full_name": "Clock Staff",
                "role": "server",
            },
            headers=owner_headers,
        )
        assert add_staff.status_code == 201, add_staff.text
        staff_user_token = create_access_token(
            add_staff.json()["user_id"], token_version=0
        )
        staff_user_headers = {"Authorization": f"Bearer {staff_user_token}"}
        staff_id = add_staff.json()["id"]

        clock_in = client.post(
            f"/restaurants/{restaurant_id}/staff/me/clock-in",
            json={},
            headers=staff_user_headers,
        )
        assert clock_in.status_code == 200, clock_in.text
        assert clock_in.json()["status"] == "in_progress"
        assert clock_in.json()["staff_id"] == staff_id

        active_res = client.get(
            f"/restaurants/{restaurant_id}/shifts/active",
            headers=owner_headers,
        )
        assert active_res.status_code == 200, active_res.text
        assert len(active_res.json()) == 1

        clock_out = client.post(
            f"/restaurants/{restaurant_id}/staff/me/clock-out",
            json={},
            headers=staff_user_headers,
        )
        assert clock_out.status_code == 200, clock_out.text
        assert clock_out.json()["status"] == "completed"
        assert clock_out.json()["actual_clock_out_at"] is not None

        events = client.get(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-events",
            headers=owner_headers,
        )
        assert events.status_code == 200, events.text
        types = [e["event_type"] for e in events.json()]
        assert "clock_in" in types
        assert "clock_out" in types

    def test_cannot_deactivate_last_active_manager(
        self, client, owner_headers, restaurant
    ):
        restaurant_id = restaurant["id"]
        manager_res = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "only.manager@example.com",
                "full_name": "Only Manager",
                "role": "manager",
            },
            headers=owner_headers,
        )
        assert manager_res.status_code == 201, manager_res.text
        manager_id = manager_res.json()["id"]

        deactivate = client.delete(
            f"/restaurants/{restaurant_id}/staff/{manager_id}",
            headers=owner_headers,
        )
        assert deactivate.status_code == 400, deactivate.text
        assert "At least one active manager" in deactivate.text


class TestBreakEvents:
    def _setup_clocked_in_staff(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "break.worker@example.com",
                "full_name": "Break Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        assert add.status_code == 201
        staff_token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        staff_id = add.json()["id"]

        clock_in = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=staff_headers,
        )
        assert clock_in.status_code == 200
        return restaurant_id, staff_id, staff_headers

    def test_break_start_and_end_updates_break_minutes(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, staff_id, staff_headers = self._setup_clocked_in_staff(
            client, owner_headers, restaurant
        )
        bs = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/break-start",
            json={},
            headers=staff_headers,
        )
        assert bs.status_code == 200, bs.text

        be = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/break-end",
            json={},
            headers=staff_headers,
        )
        assert be.status_code == 200, be.text
        assert be.json()["break_minutes"] >= 0

    def test_break_end_without_break_start_is_rejected(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, staff_id, staff_headers = self._setup_clocked_in_staff(
            client, owner_headers, restaurant
        )
        be = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/break-end",
            json={},
            headers=staff_headers,
        )
        assert be.status_code == 409, be.text
        assert "No open break" in be.text

    def test_break_start_without_clock_in_is_rejected(
        self, client, owner_headers, restaurant
    ):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "no.shift.break@example.com",
                "full_name": "No Shift Break",
                "role": "staff",
            },
            headers=owner_headers,
        )
        staff_token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {staff_token}"}
        staff_id = add.json()["id"]

        bs = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/break-start",
            json={},
            headers=staff_headers,
        )
        assert bs.status_code == 409, bs.text


class TestOvertimeRecording:
    def _create_completed_shift(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "overtime.worker@example.com",
                "full_name": "Overtime Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        assert add.status_code == 201
        token = create_access_token(add.json()["user_id"], token_version=0)
        headers = {"Authorization": f"Bearer {token}"}
        staff_id = add.json()["id"]
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in",
            json={},
            headers=headers,
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-out",
            json={},
            headers=headers,
        )

        shifts = client.get(
            f"/restaurants/{restaurant_id}/shifts", headers=owner_headers
        )
        shift_id = shifts.json()[0]["id"]
        return restaurant_id, shift_id

    def test_manager_can_record_overtime(self, client, owner_headers, restaurant):
        restaurant_id, shift_id = self._create_completed_shift(
            client, owner_headers, restaurant
        )
        res = client.patch(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/overtime",
            json={"overtime_minutes": 45, "overtime_type": "pay"},
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["overtime_minutes"] == 45
        assert data["overtime_type"] == "pay"

    def test_invalid_overtime_type_is_rejected(self, client, owner_headers, restaurant):
        restaurant_id, shift_id = self._create_completed_shift(
            client, owner_headers, restaurant
        )
        res = client.patch(
            f"/restaurants/{restaurant_id}/shifts/{shift_id}/overtime",
            json={"overtime_minutes": 30, "overtime_type": "cash"},
            headers=owner_headers,
        )
        assert res.status_code == 422, res.text


class TestPINVerification:
    def _create_staff_member(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "pin.worker@example.com",
                "full_name": "PIN Worker",
                "role": "staff",
            },
            headers=owner_headers,
        )
        token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {token}"}
        staff_id = add.json()["id"]
        return restaurant_id, staff_id, staff_headers

    def test_manager_can_set_pin_for_staff(self, client, owner_headers, restaurant):
        restaurant_id, staff_id, _ = self._create_staff_member(
            client, owner_headers, restaurant
        )
        res = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/pin",
            json={"pin": "1234"},
            headers=owner_headers,
        )
        assert res.status_code == 204, res.text

    def test_pin_clock_in_succeeds_with_correct_pin(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, staff_id, _ = self._create_staff_member(
            client, owner_headers, restaurant
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/pin",
            json={"pin": "5678"},
            headers=owner_headers,
        )
        res = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in-pin",
            json={"pin": "5678"},
        )
        assert res.status_code == 200, res.text

    def test_pin_clock_in_fails_with_wrong_pin(self, client, owner_headers, restaurant):
        restaurant_id, staff_id, _ = self._create_staff_member(
            client, owner_headers, restaurant
        )
        client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/pin",
            json={"pin": "9999"},
            headers=owner_headers,
        )
        res = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in-pin",
            json={"pin": "1111"},
        )
        assert res.status_code == 401, res.text

    def test_pin_clock_in_rejected_if_no_pin_set(
        self, client, owner_headers, restaurant
    ):
        restaurant_id, staff_id, _ = self._create_staff_member(
            client, owner_headers, restaurant
        )
        res = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/clock-in-pin",
            json={"pin": "0000"},
        )
        assert res.status_code == 400, res.text
        assert "PIN not configured" in res.text


class TestEmployeeSelfView:
    def test_employee_can_view_own_timesheet(self, client, owner_headers, restaurant):
        restaurant_id = restaurant["id"]
        add = client.post(
            f"/restaurants/{restaurant_id}/staff",
            json={
                "email": "self.view@example.com",
                "full_name": "Self View",
                "role": "staff",
            },
            headers=owner_headers,
        )
        token = create_access_token(add.json()["user_id"], token_version=0)
        staff_headers = {"Authorization": f"Bearer {token}"}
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

        res = client.get(
            f"/restaurants/{restaurant_id}/staff/me/timesheet", headers=staff_headers
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert "shifts" in data
        assert "total_worked_minutes" in data
        assert len(data["shifts"]) == 1

    def test_non_staff_cannot_view_timesheet(self, client, restaurant):
        restaurant_id = restaurant["id"]
        reg = client.post(
            "/auth/register",
            json={
                "email": "outsider.timesheet@example.com",
                "password": "TestPass123!",
                "full_name": "Outsider",
                "role": "diner",
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        res = client.get(
            f"/restaurants/{restaurant_id}/staff/me/timesheet", headers=headers
        )
        assert res.status_code == 403, res.text
