"""A worker's PIN locks after 5 wrong tries in a row, for 15 minutes.

A 4-digit PIN has 10,000 values; at 5 tries a minute with no lock it fell in
about 17 hours. Now 5 wrong tries lock it, even for the right PIN, until the
lock ends or a manager sets a new PIN. A right PIN resets the count.
"""

from datetime import datetime, timedelta, timezone

from app.models.restaurant import RestaurantStaff

PIN = "2468"
WRONG = "1357"


def _worker_with_pin(client, owner_headers, restaurant, email):
    rid = restaurant["id"]
    res = client.post(
        f"/restaurants/{rid}/staff",
        json={"email": email, "full_name": "Pin Test", "role": "server"},
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    staff_id = res.json()["id"]
    pin = client.post(
        f"/restaurants/{rid}/staff/{staff_id}/pin",
        json={"pin": PIN},
        headers=owner_headers,
    )
    assert pin.status_code == 204, pin.text
    return rid, staff_id


def _try(client, rid, staff_id, pin):
    return client.post(
        f"/restaurants/{rid}/staff/{staff_id}/clock-in-pin", json={"pin": pin}
    )


def _wrong_tries(client, rid, staff_id, n):
    for _ in range(n):
        assert _try(client, rid, staff_id, WRONG).status_code == 401


def test_five_wrong_pins_lock_it_even_for_the_right_one(
    client, owner_headers, restaurant
):
    rid, staff_id = _worker_with_pin(
        client, owner_headers, restaurant, "pin.a@example.com"
    )

    _wrong_tries(client, rid, staff_id, 5)

    locked = _try(client, rid, staff_id, PIN)
    assert locked.status_code == 429, locked.text


def test_a_right_pin_resets_the_count(client, owner_headers, restaurant):
    rid, staff_id = _worker_with_pin(
        client, owner_headers, restaurant, "pin.b@example.com"
    )

    _wrong_tries(client, rid, staff_id, 4)
    assert _try(client, rid, staff_id, PIN).status_code == 200
    clock_out = client.post(
        f"/restaurants/{rid}/staff/{staff_id}/clock-out-pin", json={"pin": PIN}
    )
    assert clock_out.status_code == 200, clock_out.text

    _wrong_tries(client, rid, staff_id, 4)
    assert _try(client, rid, staff_id, PIN).status_code == 200  # not locked


def test_a_manager_unlocks_it_by_setting_a_new_pin(client, owner_headers, restaurant):
    rid, staff_id = _worker_with_pin(
        client, owner_headers, restaurant, "pin.c@example.com"
    )
    _wrong_tries(client, rid, staff_id, 5)

    reset = client.post(
        f"/restaurants/{rid}/staff/{staff_id}/pin",
        json={"pin": "9753"},
        headers=owner_headers,
    )
    assert reset.status_code == 204, reset.text

    assert _try(client, rid, staff_id, "9753").status_code == 200


def test_the_lock_ends_by_itself(client, db, owner_headers, restaurant):
    rid, staff_id = _worker_with_pin(
        client, owner_headers, restaurant, "pin.d@example.com"
    )
    _wrong_tries(client, rid, staff_id, 5)

    staff = db.get(RestaurantStaff, staff_id)
    db.refresh(staff)
    staff.pin_locked_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.commit()

    assert _try(client, rid, staff_id, PIN).status_code == 200
