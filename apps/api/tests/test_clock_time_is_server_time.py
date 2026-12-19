"""A clock event is stamped with the moment it reaches the server. Always.

Nobody picks the time: not the worker, not the PIN terminal, not a manager
clocking someone in. A time sent in the request is ignored. Real mistakes go
through the corrections flow, which keeps the original event.
"""

from datetime import datetime, timedelta, timezone

from app.core.security import create_access_token

TWO_HOURS_AGO = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
FORGED = {"occurred_at": TWO_HOURS_AGO}


def _hire(client, owner_headers, rid, email):
    res = client.post(
        f"/restaurants/{rid}/staff",
        json={"email": email, "full_name": "Clock Test", "role": "server"},
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    token = create_access_token(res.json()["user_id"], token_version=0)
    return res.json()["id"], {"Authorization": f"Bearer {token}"}


def _assert_all_stamped_now(client, rid, staff_id, headers, expected_count):
    res = client.get(
        f"/restaurants/{rid}/staff/{staff_id}/clock-events", headers=headers
    )
    assert res.status_code == 200, res.text
    events = res.json()
    assert len(events) == expected_count
    now = datetime.now(timezone.utc)
    for event in events:
        stamped = datetime.fromisoformat(event["occurred_at"])
        if stamped.tzinfo is None:
            stamped = stamped.replace(tzinfo=timezone.utc)
        assert abs(now - stamped) < timedelta(minutes=1), event


def test_a_worker_cannot_backdate_their_own_clock_in_or_out(
    client, owner_headers, restaurant
):
    rid = restaurant["id"]
    staff_id, worker = _hire(client, owner_headers, rid, "own.clock@example.com")

    for action in ("clock-in", "clock-out"):
        res = client.post(
            f"/restaurants/{rid}/staff/me/{action}", json=FORGED, headers=worker
        )
        assert res.status_code == 200, f"{action}: {res.text}"

    _assert_all_stamped_now(client, rid, staff_id, worker, 2)


def test_clocking_someone_in_and_their_breaks_use_the_server_time(
    client, owner_headers, restaurant
):
    rid = restaurant["id"]
    staff_id, _ = _hire(client, owner_headers, rid, "managed.clock@example.com")

    for action in ("clock-in", "break-start", "break-end", "clock-out"):
        res = client.post(
            f"/restaurants/{rid}/staff/{staff_id}/{action}",
            json=FORGED,
            headers=owner_headers,
        )
        assert res.status_code == 200, f"{action}: {res.text}"

    _assert_all_stamped_now(client, rid, staff_id, owner_headers, 4)


def test_the_pin_terminal_cannot_pick_the_time(client, owner_headers, restaurant):
    rid = restaurant["id"]
    staff_id, _ = _hire(client, owner_headers, rid, "pin.clock@example.com")
    pin = client.post(
        f"/restaurants/{rid}/staff/{staff_id}/pin",
        json={"pin": "4321"},
        headers=owner_headers,
    )
    assert pin.status_code == 204, pin.text

    for action in ("clock-in-pin", "clock-out-pin"):
        res = client.post(
            f"/restaurants/{rid}/staff/{staff_id}/{action}",
            json={"pin": "4321", **FORGED},
        )
        assert res.status_code == 200, f"{action}: {res.text}"

    _assert_all_stamped_now(client, rid, staff_id, owner_headers, 2)
