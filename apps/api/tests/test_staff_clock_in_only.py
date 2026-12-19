"""Staff logins only clock in and out; the owner and managers run the restaurant.

Product rule: staff only clock in and clock out; everything else runs through
the restaurant's own account. Managers keep the panel and the restaurant's
settings. Every other role (host, server, runner, staff) keeps what the
working-time register gives a worker: clocking in and out, breaks, their own shifts, and
answering corrections to them. Before this, any active staff member could read
and change every booking, the guest records, the tables and the whole team's
shifts.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.timezone import default_today
from tests.hiring import hire


def _hire(client, owner_headers, restaurant_id: str, *, role: str, email: str):
    """The owner adds a new worker. Returns (staff_id, their headers)."""
    return hire(
        client,
        owner_headers,
        restaurant_id,
        email=email,
        full_name=f"Prueba {role}",
        role=role,
    )


@pytest.fixture
def team(client, owner_headers, restaurant):
    rid = restaurant["id"]
    server_id, server = _hire(
        client, owner_headers, rid, role="server", email="camarero@example.com"
    )
    manager_id, manager = _hire(
        client, owner_headers, rid, role="manager", email="encargada@example.com"
    )
    return {
        "rid": rid,
        "name": restaurant["name"],
        "server_id": server_id,
        "server": server,
        "manager_id": manager_id,
        "manager": manager,
    }


# One request per part of the panel. They all rely on the same access check,
# so each router is represented once rather than every route repeated.
PANEL = [
    ("get", "/reservations/restaurant/{rid}", {}),
    ("get", "/reservations/restaurant/{rid}/stats", {}),
    ("get", "/restaurants/{rid}/host-board", {"params": {"date": "{today}"}}),
    (
        "get",
        "/restaurants/{rid}/host-board/assignments",
        {"params": {"date": "{today}"}},
    ),
    ("get", "/restaurants/{rid}/guests", {}),
    ("get", "/restaurants/{rid}/tables", {}),
    (
        "post",
        "/restaurants/{rid}/tables",
        {"json": {"name": "Table 9", "min_capacity": 1, "max_capacity": 4}},
    ),
    ("get", "/restaurants/{rid}/zones", {}),
    ("get", "/waitlist/restaurant/{rid}", {}),
    # Visible reviews are public; hidden ones are the panel's.
    ("get", "/restaurants/{rid}/reviews", {"params": {"include_hidden": "true"}}),
    ("get", "/restaurants/{rid}/settings", {}),
    ("get", "/restaurants/{rid}/staff", {}),
    ("get", "/restaurants/{rid}/staff/roles", {}),
    ("get", "/restaurants/{rid}/shifts", {}),
    ("get", "/restaurants/{rid}/shifts/active", {}),
]


def _call(client, team, method: str, path: str, kwargs: dict, headers: dict):
    today = default_today().isoformat()
    params = {k: v.format(today=today) for k, v in kwargs.get("params", {}).items()}
    extra = {"params": params} if params else {}
    if "json" in kwargs:
        extra["json"] = kwargs["json"]
    return getattr(client, method)(
        path.format(rid=team["rid"]), headers=headers, **extra
    )


@pytest.mark.parametrize(
    "method,path,kwargs", PANEL, ids=[f"{m} {p}" for m, p, _ in PANEL]
)
def test_a_server_is_refused_the_panel(client, team, method, path, kwargs):
    res = _call(client, team, method, path, kwargs, team["server"])

    assert res.status_code == 403, res.text


@pytest.mark.parametrize(
    "method,path,kwargs", PANEL, ids=[f"{m} {p}" for m, p, _ in PANEL]
)
def test_a_manager_still_runs_the_panel(client, team, method, path, kwargs):
    res = _call(client, team, method, path, kwargs, team["manager"])

    assert res.status_code in (200, 201), res.text


def test_a_server_cannot_open_a_booking(client, team, diner_headers):
    booked = client.post(
        "/reservations",
        json={
            "restaurant_id": team["rid"],
            "party_size": 2,
            "reservation_date": (default_today() + timedelta(days=1)).isoformat(),
            "reservation_start": "13:00",
        },
        headers=diner_headers,
    )
    assert booked.status_code == 201, booked.text

    res = client.get(f"/reservations/{booked.json()['id']}", headers=team["server"])

    assert res.status_code == 403, res.text


def test_a_server_cannot_change_a_table(client, team, owner_headers):
    table_id = client.get(
        f"/restaurants/{team['rid']}/tables", headers=owner_headers
    ).json()[0]["id"]

    res = client.patch(
        f"/tables/{table_id}", json={"name": "Table X"}, headers=team["server"]
    )

    assert res.status_code == 403, res.text


def test_a_server_cannot_see_the_restaurants_support_tickets(
    client, team, owner_headers
):
    opened = client.post(
        "/support/tickets",
        json={"subject": "Factura", "body": "Duda sobre la factura"},
        headers=owner_headers,
    )
    assert opened.status_code == 200, opened.text

    listed = client.get("/support/tickets", headers=team["server"])
    opened_by_server = client.post(
        "/support/tickets",
        json={"subject": "Hola", "body": "Prueba"},
        headers=team["server"],
    )

    assert listed.status_code == 200, listed.text
    assert listed.json()["items"] == []
    assert opened_by_server.status_code == 403, opened_by_server.text
    assert (
        client.get(
            f"/support/tickets/{opened.json()['id']}", headers=team["server"]
        ).status_code
        == 403
    )


def test_a_manager_still_sees_the_support_tickets(client, team, owner_headers):
    opened = client.post(
        "/support/tickets",
        json={"subject": "Factura", "body": "Duda sobre la factura"},
        headers=owner_headers,
    )

    listed = client.get("/support/tickets", headers=team["manager"])

    assert [t["id"] for t in listed.json()["items"]] == [opened.json()["id"]]


# ── What a worker keeps ────────────────────────────────────────────────────────


def test_a_server_still_clocks_in_and_out(client, team):
    base = f"/restaurants/{team['rid']}/staff/me"

    assert (
        client.post(f"{base}/clock-in", json={}, headers=team["server"]).status_code
        == 200
    )
    assert (
        client.post(f"{base}/clock-out", json={}, headers=team["server"]).status_code
        == 200
    )


def test_a_server_still_takes_breaks_and_sees_their_clock_events(client, team):
    base = f"/restaurants/{team['rid']}/staff/{team['server_id']}"
    server = team["server"]

    for action in ("clock-in", "break-start", "break-end", "clock-out"):
        res = client.post(f"{base}/{action}", json={}, headers=server)
        assert res.status_code == 200, f"{action}: {res.text}"
    events = client.get(f"{base}/clock-events", headers=server)

    assert events.status_code == 200, events.text
    assert len(events.json()) == 4


def test_a_server_cannot_clock_in_a_coworker(client, team):
    res = client.post(
        f"/restaurants/{team['rid']}/staff/{team['manager_id']}/clock-in",
        json={},
        headers=team["server"],
    )

    assert res.status_code == 403, res.text


def test_a_server_still_sees_their_own_shifts_and_answers_corrections(
    client, team, owner_headers
):
    base = f"/restaurants/{team['rid']}"
    me = f"{base}/staff/me"
    server = team["server"]
    client.post(f"{me}/clock-in", json={}, headers=server)
    client.post(f"{me}/clock-out", json={}, headers=server)
    shift_id = client.get(f"{me}/timesheet", headers=server).json()["shifts"][0]["id"]
    earlier = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    proposed = client.post(
        f"{base}/shifts/{shift_id}/corrections",
        json={
            "field_name": "clock_in",
            "new_value": earlier,
            "reason": "Olvidó fichar",
        },
        headers=owner_headers,
    )
    assert proposed.status_code == 201, proposed.text

    pending = client.get(f"{me}/corrections", headers=server)
    answered = client.post(
        f"{base}/corrections/{proposed.json()['id']}/approve", headers=server
    )

    assert pending.status_code == 200, pending.text
    assert [c["id"] for c in pending.json()] == [proposed.json()["id"]]
    assert answered.status_code == 200, answered.text


# ── Where a worker works ───────────────────────────────────────────────────────


def test_a_worker_can_see_where_they_work(client, team):
    res = client.get("/staff/me/memberships", headers=team["server"])

    assert res.status_code == 200, res.text
    assert res.json() == [
        {
            "staff_id": team["server_id"],
            "restaurant_id": team["rid"],
            "restaurant_name": team["name"],
            "role": "server",
        }
    ]


def test_a_removed_worker_works_nowhere(client, team, owner_headers):
    removed = client.delete(
        f"/restaurants/{team['rid']}/staff/{team['server_id']}", headers=owner_headers
    )
    assert removed.status_code == 204, removed.text

    res = client.get("/staff/me/memberships", headers=team["server"])

    assert res.json() == []
