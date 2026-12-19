from datetime import timedelta

from app.core.timezone import default_today


def _future_date(days: int = 7) -> str:
    return (default_today() + timedelta(days=days)).isoformat()


class TestHostBoardData:
    def test_returns_slots_tables_and_reservations(
        self, client, owner_headers, diner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_date(8)

        created = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": target_date,
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert created.status_code == 201, created.text

        res = client.get(
            f"/restaurants/{rid}/host-board",
            params={"date": target_date, "service": "all"},
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["restaurant_id"] == rid
        assert body["date"] == target_date
        assert len(body["tables"]) >= 1
        assert len(body["slots"]) > 0
        assert "blocked_by_reservations" in body["slots"][0]
        assert "blocked_by_sessions" in body["slots"][0]
        assert any(item["id"] == created.json()["id"] for item in body["reservations"])


class TestHostBoardInspection:
    def test_inspect_full_slot_returns_alternatives(
        self, client, owner_headers, diner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_date(9)

        first = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": target_date,
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert first.status_code == 201, first.text

        inspected = client.get(
            f"/restaurants/{rid}/host-board/inspect",
            params={
                "date": target_date,
                "time": "14:00",
                "party_size": 2,
            },
            headers=owner_headers,
        )
        assert inspected.status_code == 200, inspected.text
        payload = inspected.json()
        assert payload["slot_state"] == "full"
        assert payload["is_available"] is False
        assert isinstance(payload["reason"], str) and len(payload["reason"]) > 0
        assert len(payload["blocked_tables"]) >= 1
        assert len(payload["alternative_times"]) >= 1


class TestHostBoardMove:
    def test_move_reservation_with_explicit_table(
        self, client, owner_headers, diner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_date(10)

        table2 = client.post(
            f"/restaurants/{rid}/tables",
            json={
                "name": "Table 2",
                "min_capacity": 1,
                "max_capacity": 8,
                "zone": "indoor",
            },
            headers=owner_headers,
        )
        assert table2.status_code == 201, table2.text

        reservation_a = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": target_date,
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert reservation_a.status_code == 201, reservation_a.text

        reservation_b = client.post(
            "/reservations",
            json={
                "restaurant_id": rid,
                "party_size": 2,
                "reservation_date": target_date,
                "reservation_start": "16:00",
            },
            headers=diner_headers,
        )
        assert reservation_b.status_code == 201, reservation_b.text

        moved = client.post(
            f"/restaurants/{rid}/host-board/reservations/{reservation_b.json()['id']}/move",
            json={
                "reservation_date": target_date,
                "reservation_start": "14:00",
                "party_size": 2,
                "table_id": table2.json()["id"],
            },
            headers=owner_headers,
        )
        assert moved.status_code == 200, moved.text
        moved_payload = moved.json()
        assert moved_payload["reservation_start"].startswith("14:00")
        assert moved_payload["table_id"] == table2.json()["id"]


class TestHostBoardAssignments:
    def test_assignment_crud_and_host_board_integration(
        self, client, owner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_date(11)

        tables = client.get(
            f"/restaurants/{rid}/tables",
            headers=owner_headers,
        )
        assert tables.status_code == 200, tables.text
        table_id = tables.json()[0]["id"]

        server_member = client.post(
            f"/restaurants/{rid}/staff",
            json={
                "email": "server.assignment@example.com",
                "full_name": "Server Assignment",
                "role": "server",
            },
            headers=owner_headers,
        )
        assert server_member.status_code == 201, server_member.text
        staff_id = server_member.json()["id"]

        upsert = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": target_date,
                "service": "lunch",
                "staff_id": staff_id,
            },
            headers=owner_headers,
        )
        assert upsert.status_code == 200, upsert.text
        upsert_payload = upsert.json()
        assert upsert_payload["table_id"] == table_id
        assert upsert_payload["staff_id"] == staff_id
        assert upsert_payload["service"] == "lunch"

        listed = client.get(
            f"/restaurants/{rid}/host-board/assignments",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert listed.status_code == 200, listed.text
        listed_payload = listed.json()
        assert any(
            item["table_id"] == table_id and item["staff_id"] == staff_id
            for item in listed_payload
        )

        board = client.get(
            f"/restaurants/{rid}/host-board",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert board.status_code == 200, board.text
        board_table = next(
            item for item in board.json()["tables"] if item["id"] == table_id
        )
        assert board_table["assigned_server_id"] == staff_id
        assert board_table["assigned_server"] == "Server Assignment"
        assert board_table["assignment_service"] == "lunch"

        deleted = client.delete(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert deleted.status_code == 204, deleted.text

        board_after_delete = client.get(
            f"/restaurants/{rid}/host-board",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert board_after_delete.status_code == 200, board_after_delete.text
        board_table_after_delete = next(
            item
            for item in board_after_delete.json()["tables"]
            if item["id"] == table_id
        )
        assert board_table_after_delete["assigned_server_id"] is None
        assert board_table_after_delete["assigned_server"] is None
        assert board_table_after_delete["assignment_service"] is None

    def test_rejects_non_assignable_roles(self, client, owner_headers, restaurant):
        rid = restaurant["id"]
        target_date = _future_date(12)

        tables = client.get(
            f"/restaurants/{rid}/tables",
            headers=owner_headers,
        )
        assert tables.status_code == 200, tables.text
        table_id = tables.json()[0]["id"]

        host_member = client.post(
            f"/restaurants/{rid}/staff",
            json={
                "email": "host.assignment@example.com",
                "full_name": "Host Assignment",
                "role": "host",
            },
            headers=owner_headers,
        )
        assert host_member.status_code == 201, host_member.text
        host_staff_id = host_member.json()["id"]

        attempted = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": target_date,
                "service": "dinner",
                "staff_id": host_staff_id,
            },
            headers=owner_headers,
        )
        assert attempted.status_code == 400, attempted.text
        assert "cannot be assigned to tables" in attempted.json()["detail"]

    def test_service_all_assignment_applies_to_service_context(
        self, client, owner_headers, restaurant
    ):
        rid = restaurant["id"]
        target_date = _future_date(13)

        tables = client.get(
            f"/restaurants/{rid}/tables",
            headers=owner_headers,
        )
        assert tables.status_code == 200, tables.text
        table_id = tables.json()[0]["id"]

        server_member = client.post(
            f"/restaurants/{rid}/staff",
            json={
                "email": "server.all.assignment@example.com",
                "full_name": "Service All",
                "role": "server",
            },
            headers=owner_headers,
        )
        assert server_member.status_code == 201, server_member.text
        staff_id = server_member.json()["id"]

        upsert = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": target_date,
                "service": "all",
                "staff_id": staff_id,
            },
            headers=owner_headers,
        )
        assert upsert.status_code == 200, upsert.text

        listed_lunch = client.get(
            f"/restaurants/{rid}/host-board/assignments",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert listed_lunch.status_code == 200, listed_lunch.text
        listed_lunch_payload = listed_lunch.json()
        assert any(
            item["table_id"] == table_id and item["service"] == "all"
            for item in listed_lunch_payload
        )

        board_lunch = client.get(
            f"/restaurants/{rid}/host-board",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        assert board_lunch.status_code == 200, board_lunch.text
        table_payload = next(
            item for item in board_lunch.json()["tables"] if item["id"] == table_id
        )
        assert table_payload["assigned_server_id"] == staff_id
        assert table_payload["assignment_service"] == "all"


def _hire_server(client, owner_headers, rid, email, name="Server Source"):
    member = client.post(
        f"/restaurants/{rid}/staff",
        json={"email": email, "full_name": name, "role": "server"},
        headers=owner_headers,
    )
    assert member.status_code == 201, member.text
    return member.json()["id"]


class TestAssignmentSource:
    def test_manual_upsert_is_marked_manual(self, client, owner_headers, restaurant):
        rid = restaurant["id"]
        target_date = _future_date(12)
        table_id = client.get(
            f"/restaurants/{rid}/tables", headers=owner_headers
        ).json()[0]["id"]
        staff_id = _hire_server(client, owner_headers, rid, "source.manual@example.com")

        upsert = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": target_date,
                "service": "lunch",
                "staff_id": staff_id,
            },
            headers=owner_headers,
        )
        assert upsert.status_code == 200, upsert.text
        assert upsert.json()["source"] == "manual"

        board = client.get(
            f"/restaurants/{rid}/host-board",
            params={"date": target_date, "service": "lunch"},
            headers=owner_headers,
        )
        table = next(t for t in board.json()["tables"] if t["id"] == table_id)
        assert table["assignment_source"] == "manual"

    def test_manual_upsert_over_auto_row_turns_manual(
        self, client, db, owner_headers, restaurant
    ):
        from datetime import date as date_cls

        from app.models.table_server_assignment import TableServerAssignment

        rid = restaurant["id"]
        target_date = _future_date(13)
        table_id = client.get(
            f"/restaurants/{rid}/tables", headers=owner_headers
        ).json()[0]["id"]
        first = _hire_server(
            client, owner_headers, rid, "source.auto1@example.com", "Auto Uno"
        )
        second = _hire_server(
            client, owner_headers, rid, "source.auto2@example.com", "Auto Dos"
        )
        db.add(
            TableServerAssignment(
                restaurant_id=rid,
                table_id=table_id,
                staff_id=first,
                assignment_date=date_cls.fromisoformat(target_date),
                service="lunch",
                source="auto",
            )
        )
        db.commit()

        upsert = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": target_date,
                "service": "lunch",
                "staff_id": second,
            },
            headers=owner_headers,
        )
        assert upsert.status_code == 200, upsert.text
        assert upsert.json()["source"] == "manual"
        assert upsert.json()["staff_id"] == second
