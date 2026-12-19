"""Removing someone from a restaurant's staff ends their access to it.

Removal is a soft delete: the staff row stays, marked inactive, so the
person's shifts survive for the labour inspection, and their account and
login stay valid. So access has to depend on the row being active, not on it
existing. Before it did, a removed employee could still rename the
restaurant, change its public address and phone, overwrite its tax id and
read every booking, diners' names and phone numbers included.
"""

from datetime import datetime, timedelta, timezone

from app.models.restaurant import Restaurant
from tests.hiring import hire

WORKER = {
    "email": "camarera@example.com",
    "full_name": "Camarera Prueba",
    "role": "host",
}


def _hire(
    client,
    owner_headers,
    restaurant_id: str,
    *,
    role: str = WORKER["role"],
    email: str = WORKER["email"],
) -> tuple[str, dict]:
    """The owner adds a new worker. Returns (staff_id, their headers)."""
    return hire(
        client,
        owner_headers,
        restaurant_id,
        email=email,
        full_name=WORKER["full_name"],
        role=role,
    )


def _remove(client, owner_headers, restaurant_id: str, staff_id: str) -> None:
    res = client.delete(
        f"/restaurants/{restaurant_id}/staff/{staff_id}", headers=owner_headers
    )
    assert res.status_code == 204, res.text


def _bookings(client, restaurant_id: str, headers: dict):
    return client.get(f"/reservations/restaurant/{restaurant_id}", headers=headers)


def _my_clock(client, restaurant_id: str, headers: dict):
    """A host's access: their own clock, not the panel."""
    return client.get(
        f"/restaurants/{restaurant_id}/staff/me/timesheet", headers=headers
    )


def _work_a_shift(client, restaurant_id: str, staff_id: str, worker: dict) -> None:
    base = f"/restaurants/{restaurant_id}/staff/{staff_id}"
    assert client.post(f"{base}/clock-in", json={}, headers=worker).status_code == 200
    assert client.post(f"{base}/clock-out", json={}, headers=worker).status_code == 200


def test_an_active_member_still_reaches_their_own_clock(
    client, owner_headers, restaurant
):
    _, worker = _hire(client, owner_headers, restaurant["id"])

    res = _my_clock(client, restaurant["id"], worker)

    assert res.status_code == 200, res.text


def test_a_removed_member_cannot_edit_the_restaurant(
    client, db, owner_headers, restaurant
):
    staff_id, worker = _hire(client, owner_headers, restaurant["id"])
    _remove(client, owner_headers, restaurant["id"], staff_id)

    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"name": "Restaurante Secuestrado"},
        headers=worker,
    )

    assert res.status_code == 403, res.text
    assert db.get(Restaurant, restaurant["id"]).name == restaurant["name"]


def test_a_removed_manager_cannot_read_the_bookings(client, owner_headers, restaurant):
    # Managers are the staff who read bookings; hosts only clock in. A
    # restaurant must keep an active manager, so a second one is hired before
    # the first is removed.
    _hire(
        client,
        owner_headers,
        restaurant["id"],
        role="manager",
        email="otra@example.com",
    )
    staff_id, manager = _hire(client, owner_headers, restaurant["id"], role="manager")
    assert _bookings(client, restaurant["id"], manager).status_code == 200
    _remove(client, owner_headers, restaurant["id"], staff_id)

    res = _bookings(client, restaurant["id"], manager)

    assert res.status_code == 403, res.text


def test_adding_a_removed_member_back_restores_their_access(
    client, owner_headers, restaurant
):
    staff_id, worker = _hire(client, owner_headers, restaurant["id"])
    _remove(client, owner_headers, restaurant["id"], staff_id)
    assert _my_clock(client, restaurant["id"], worker).status_code == 403

    rehired = client.post(
        f"/restaurants/{restaurant['id']}/staff", json=WORKER, headers=owner_headers
    )

    assert rehired.status_code == 201, rehired.text
    assert _my_clock(client, restaurant["id"], worker).status_code == 200


def test_the_owner_still_sees_a_removed_workers_shifts(
    client, owner_headers, restaurant
):
    # Time records must be kept for the labour inspection after someone
    # leaves, so removing them must not hide their shifts from the owner.
    staff_id, worker = _hire(client, owner_headers, restaurant["id"])
    _work_a_shift(client, restaurant["id"], staff_id, worker)
    _remove(client, owner_headers, restaurant["id"], staff_id)

    res = client.get(
        f"/restaurants/{restaurant['id']}/shifts",
        params={"staff_id": staff_id},
        headers=owner_headers,
    )

    assert res.status_code == 200, res.text
    assert len(res.json()) == 1


def test_a_removed_worker_can_still_answer_a_correction_to_their_own_shift(
    client, owner_headers, restaurant
):
    # The one path that still serves former staff: whoever a correction
    # concerns may answer it, even after leaving. It does not use the access
    # check fixed here, and that fix must leave it alone.
    staff_id, worker = _hire(client, owner_headers, restaurant["id"])
    _work_a_shift(client, restaurant["id"], staff_id, worker)
    base = f"/restaurants/{restaurant['id']}"
    shift_id = client.get(f"{base}/shifts", headers=owner_headers).json()[0]["id"]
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
    _remove(client, owner_headers, restaurant["id"], staff_id)

    res = client.post(
        f"{base}/corrections/{proposed.json()['id']}/approve", headers=worker
    )

    assert res.status_code == 200, res.text
    assert res.json()["status"] == "approved"
