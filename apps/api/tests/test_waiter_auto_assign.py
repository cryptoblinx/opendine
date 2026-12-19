"""The app splits a service's tables among the waiters on the shift rota.

Claude is always faked: `ask_claude_for_split` returns None (the fixed rule
runs) unless a test says otherwise.
"""

from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytest

from app.core.timezone import default_today
from app.models.staff_ops import StaffShift
from app.models.table import Table
from app.models.table_server_assignment import TableServerAssignment
from app.services import waiter_auto_assign_service as svc
from tests.hiring import hire


@pytest.fixture(autouse=True)
def _no_real_claude():
    with patch.object(svc, "ask_claude_for_split", return_value=None) as fake:
        yield fake


def _day(offset: int = 20) -> date:
    return default_today() + timedelta(days=offset)


def _ai_restaurant(client, db, owner_headers, restaurant):
    """Lunch 13:00-16:00 and dinner 20:00-23:30 every day."""
    rid = restaurant["id"]
    hours = []
    for day in range(7):
        hours.append({"day_of_week": day, "opens_at": "13:00", "closes_at": "16:00"})
        hours.append({"day_of_week": day, "opens_at": "20:00", "closes_at": "23:30"})
    res = client.put(f"/restaurants/{rid}/hours", json=hours, headers=owner_headers)
    assert res.status_code == 200, res.text
    return rid


def _tables(db, rid, count: int = 4) -> list[str]:
    """`count` more tables in a row, 2 seats each, plus the fixture's first table."""
    ids = []
    for i in range(count):
        table = Table(
            restaurant_id=rid,
            name=f"T{i}",
            min_capacity=1,
            max_capacity=2,
            zone="indoor",
            pos_x=float(i * 10),
            pos_y=0.0,
        )
        db.add(table)
        db.flush()
        ids.append(table.id)
    db.commit()
    return ids


def _server(client, owner_headers, rid, name: str, role: str = "server") -> str:
    staff_id, _ = hire(
        client,
        owner_headers,
        rid,
        email=f"{name.lower()}@example.com",
        full_name=name,
        role=role,
    )
    return staff_id


def _shift(client, owner_headers, rid, staff_id, day: date, start: str, end: str):
    start_at = datetime.combine(day, datetime.strptime(start, "%H:%M").time())
    end_at = datetime.combine(day, datetime.strptime(end, "%H:%M").time())
    if end_at <= start_at:
        end_at += timedelta(days=1)
    res = client.post(
        f"/restaurants/{rid}/shifts",
        json={
            "staff_id": staff_id,
            "scheduled_start_at": start_at.isoformat(),
            "scheduled_end_at": end_at.isoformat(),
        },
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def _auto(client, owner_headers, rid, day: date, service="dinner", mode="if_empty"):
    return client.post(
        f"/restaurants/{rid}/host-board/auto-assign",
        json={"date": day.isoformat(), "service": service, "mode": mode},
        headers=owner_headers,
    )


def _rows(db, rid, day: date, service: str) -> list[TableServerAssignment]:
    db.expire_all()
    return (
        db.query(TableServerAssignment)
        .filter(
            TableServerAssignment.restaurant_id == rid,
            TableServerAssignment.assignment_date == day,
            TableServerAssignment.service == service,
        )
        .all()
    )


def test_splits_dinner_among_servers_on_shift(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    _tables(db, rid)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    _shift(client, owner_headers, rid, luis, day, "19:30", "23:30")

    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["method"] == "rule"
    assert body["reason"] is None
    assert len(body["assignments"]) == 5
    assert {a["staff_id"] for a in body["assignments"]} == {ana, luis}
    assert all(a["source"] == "auto" for a in body["assignments"])
    assert len(_rows(db, rid, day, "dinner")) == 5


def test_uses_claude_answer_when_valid(
    client, db, owner_headers, restaurant, _no_real_claude
):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    only_table = db.query(Table).filter(Table.restaurant_id == rid).one().id
    _no_real_claude.return_value = {only_table: ana}

    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    assert res.json()["method"] == "ai"
    assert [(a["table_id"], a["staff_id"]) for a in res.json()["assignments"]] == [
        (only_table, ana)
    ]


def test_short_overlap_and_cancelled_shifts_do_not_count(
    client, db, owner_headers, restaurant
):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "23:00", "23:30")
    cancelled = _shift(client, owner_headers, rid, luis, day, "19:30", "23:30")
    db.get(StaffShift, cancelled).status = "cancelled"
    db.commit()

    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    assert res.json()["reason"] == "no_servers_on_shift"
    assert res.json()["method"] == "none"
    assert _rows(db, rid, day, "dinner") == []


def test_midnight_shift_counts_for_dinner(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:00", "01:00")

    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    assert {a["staff_id"] for a in res.json()["assignments"]} == {ana}


def test_managers_are_not_split_in(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    boss = _server(client, owner_headers, rid, "Jefa", role="manager")
    _shift(client, owner_headers, rid, boss, day, "19:30", "23:30")

    res = _auto(client, owner_headers, rid, day)

    assert res.json()["reason"] == "no_servers_on_shift"


def test_if_empty_leaves_existing_rows(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    tables = _tables(db, rid)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    put = client.put(
        f"/restaurants/{rid}/host-board/tables/{tables[0]}/assignment",
        json={"assignment_date": day.isoformat(), "service": "dinner", "staff_id": ana},
        headers=owner_headers,
    )
    assert put.status_code == 200, put.text

    res = _auto(client, owner_headers, rid, day)

    assert res.json()["reason"] == "already_assigned"
    assert len(_rows(db, rid, day, "dinner")) == 1


def test_redo_keeps_manual_rows_and_all_day_rows(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    tables = _tables(db, rid)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    first = _auto(client, owner_headers, rid, day)
    assert first.json()["method"] == "rule"
    for table_id, service in ((tables[0], "dinner"), (tables[1], "all")):
        put = client.put(
            f"/restaurants/{rid}/host-board/tables/{table_id}/assignment",
            json={
                "assignment_date": day.isoformat(),
                "service": service,
                "staff_id": luis,
            },
            headers=owner_headers,
        )
        assert put.status_code == 200, put.text

    res = _auto(client, owner_headers, rid, day, mode="redo")

    assert res.status_code == 200, res.text
    dinner = {r.table_id: r for r in _rows(db, rid, day, "dinner")}
    assert dinner[tables[0]].source == "manual"
    assert dinner[tables[0]].staff_id == luis
    assert tables[1] not in dinner
    assert [r.staff_id for r in _rows(db, rid, day, "all")] == [luis]
    auto = [r for r in dinner.values() if r.source == "auto"]
    assert auto and all(r.staff_id == ana for r in auto)


def test_concurrent_if_empty_does_not_fail(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    tables = _tables(db, rid, count=1)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    # Another request already wrote this table's row after our emptiness check.
    db.add(
        TableServerAssignment(
            restaurant_id=rid,
            table_id=tables[0],
            staff_id=ana,
            assignment_date=day,
            service="dinner",
            source="auto",
        )
    )
    db.commit()

    with patch.object(svc, "_service_has_rows", return_value=False):
        res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    rows = {r.table_id: r for r in _rows(db, rid, day, "dinner")}
    assert rows[tables[0]].staff_id == ana
    assert len(rows) == 2  # the other request's table kept, the free one split


def test_closed_service_returns_service_closed(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    hours = [
        {"day_of_week": d, "opens_at": "20:00", "closes_at": "23:30"} for d in range(7)
    ]
    client.put(f"/restaurants/{rid}/hours", json=hours, headers=owner_headers)

    res = _auto(client, owner_headers, rid, day, service="lunch")

    assert res.status_code == 200, res.text
    assert res.json()["reason"] == "service_closed"


def test_always_available_on_the_host_board(client, db, owner_headers, restaurant):
    # Without an Anthropic key the fixed rule does the split, so it is never off.
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    board = client.get(
        f"/restaurants/{rid}/host-board",
        params={"date": _day().isoformat(), "service": "dinner"},
        headers=owner_headers,
    )
    assert board.json()["auto_assign_available"] is True


def test_service_all_is_rejected(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    assert _auto(client, owner_headers, rid, _day(), service="all").status_code == 422


def test_other_staff_cannot_split(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    _, waiter_headers = hire(
        client,
        owner_headers,
        rid,
        email="w@example.com",
        full_name="Waiter",
        role="server",
    )
    res = _auto(client, waiter_headers, rid, _day())
    assert res.status_code == 403


def test_exactly_one_hour_of_overlap_counts(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "17:00", "21:00")
    _shift(client, owner_headers, rid, luis, day, "17:00", "20:59")

    res = _auto(client, owner_headers, rid, day)

    assert {a["staff_id"] for a in res.json()["assignments"]} == {ana}


def test_manual_change_during_split_keeps_the_rest(
    client, db, owner_headers, restaurant, _no_real_claude
):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    tables = _tables(db, rid, count=3)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")

    def manager_sets_one_table_meanwhile(*_args):
        db.add(
            TableServerAssignment(
                restaurant_id=rid,
                table_id=tables[1],
                staff_id=luis,
                assignment_date=day,
                service="dinner",
                source="manual",
            )
        )
        db.commit()
        return None

    _no_real_claude.side_effect = manager_sets_one_table_meanwhile
    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    rows = {r.table_id: r for r in _rows(db, rid, day, "dinner")}
    assert rows[tables[1]].source == "manual" and rows[tables[1]].staff_id == luis
    assert len(rows) == 4
    assert all(r.source == "auto" for t, r in rows.items() if t != tables[1])


def test_redo_keeps_the_existing_rows_when_the_split_crashes(
    client, db, owner_headers, restaurant
):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    _tables(db, rid)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    assert _auto(client, owner_headers, rid, day).json()["method"] == "rule"

    with patch.object(svc, "split_by_rule", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            _auto(client, owner_headers, rid, day, mode="redo")

    assert len(_rows(db, rid, day, "dinner")) == 5


def test_past_service_is_not_split(client, db, owner_headers, restaurant):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    day = default_today() - timedelta(days=1)
    ana = _server(client, owner_headers, rid, "Ana")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")

    res = _auto(client, owner_headers, rid, day)

    assert res.status_code == 200, res.text
    assert res.json()["reason"] == "past_date"
    assert _rows(db, rid, day, "dinner") == []


def test_whole_day_hand_change_replaces_the_existing_service_rows(
    client, db, owner_headers, restaurant
):
    rid = _ai_restaurant(client, db, owner_headers, restaurant)
    tables = _tables(db, rid)
    day = _day()
    ana = _server(client, owner_headers, rid, "Ana")
    luis = _server(client, owner_headers, rid, "Luis")
    _shift(client, owner_headers, rid, ana, day, "19:30", "23:30")
    _auto(client, owner_headers, rid, day)

    put = client.put(
        f"/restaurants/{rid}/host-board/tables/{tables[0]}/assignment",
        json={"assignment_date": day.isoformat(), "service": "all", "staff_id": luis},
        headers=owner_headers,
    )
    assert put.status_code == 200, put.text

    board = client.get(
        f"/restaurants/{rid}/host-board",
        params={"date": day.isoformat(), "service": "dinner"},
        headers=owner_headers,
    )
    table = next(t for t in board.json()["tables"] if t["id"] == tables[0])
    assert table["assigned_server_id"] == luis
    assert table["assignment_source"] == "manual"
