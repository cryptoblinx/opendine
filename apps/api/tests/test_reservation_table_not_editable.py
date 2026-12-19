"""Editing a reservation never changes its table.

The diner does not know the table until they arrive; to change it they ask the
host, who moves it on the host board (which checks the table is the
restaurant's, fits the party and is free). The edit endpoint keeps the diner's
notes and special requests, and cancelling.
"""

from datetime import timedelta

from app.core.timezone import default_today


def _book(client, diner_headers, rid):
    res = client.post(
        "/reservations",
        json={
            "restaurant_id": rid,
            "party_size": 2,
            "reservation_date": (default_today() + timedelta(days=15)).isoformat(),
            "reservation_start": "14:00",
        },
        headers=diner_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()


def _another_table(client, owner_headers, rid):
    res = client.post(
        f"/restaurants/{rid}/tables",
        json={"name": "Terrace table", "min_capacity": 1, "max_capacity": 8},
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_a_diner_cannot_move_their_booking_to_another_table(
    client, diner_headers, owner_headers, restaurant
):
    booking = _book(client, diner_headers, restaurant["id"])
    other = _another_table(client, owner_headers, restaurant["id"])

    res = client.patch(
        f"/reservations/{booking['id']}",
        json={"table_id": other, "special_requests": "Cerca de la ventana"},
        headers=diner_headers,
    )

    assert res.status_code == 200, res.text
    assert res.json()["table_id"] == booking["table_id"]
    assert res.json()["special_requests"] == "Cerca de la ventana"


def test_staff_move_tables_on_the_host_board_not_through_the_edit(
    client, diner_headers, owner_headers, restaurant
):
    booking = _book(client, diner_headers, restaurant["id"])
    other = _another_table(client, owner_headers, restaurant["id"])

    res = client.patch(
        f"/reservations/{booking['id']}",
        json={"table_id": other},
        headers=owner_headers,
    )

    assert res.status_code == 200, res.text
    assert res.json()["table_id"] == booking["table_id"]
