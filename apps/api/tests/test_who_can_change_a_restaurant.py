"""Only the owner, platform admins and active managers change a restaurant.

Its name (and so its public web address), address, phone, policies, tax id,
WhatsApp and AI-booking switches and opening hours are its public face and
its identity. Any active member of the staff, a host or a server included,
used to be able to change all of them through the API. Nothing in the web app
relied on that: every dashboard page finds its restaurant through
/restaurants/me, which only returns restaurants the user owns.
"""

from app.models.restaurant import Restaurant
from tests.hiring import hire

HOURS = [
    {"day_of_week": d, "opens_at": "12:00", "closes_at": "16:00", "is_closed": False}
    for d in range(7)
]


def _member(client, owner_headers, restaurant_id: str, role: str) -> dict:
    """A new worker the owner adds with `role`. Returns their headers."""
    _, headers = hire(
        client,
        owner_headers,
        restaurant_id,
        email=f"{role}@example.com",
        full_name=f"Equipo {role}",
        role=role,
    )
    return headers


def test_a_host_cannot_change_the_restaurant(client, db, owner_headers, restaurant):
    host = _member(client, owner_headers, restaurant["id"], "host")

    res = client.patch(
        f"/restaurants/{restaurant['id']}", json={"name": "Otro Nombre"}, headers=host
    )

    assert res.status_code == 403, res.text
    assert db.get(Restaurant, restaurant["id"]).name == restaurant["name"]


def test_a_host_cannot_change_its_settings(client, owner_headers, restaurant):
    host = _member(client, owner_headers, restaurant["id"], "host")

    res = client.post(
        f"/restaurants/{restaurant['id']}/settings",
        json={"whatsapp_enabled": True},
        headers=host,
    )

    assert res.status_code == 403, res.text


def test_a_host_cannot_replace_its_opening_hours(client, owner_headers, restaurant):
    host = _member(client, owner_headers, restaurant["id"], "host")

    res = client.put(f"/restaurants/{restaurant['id']}/hours", json=HOURS, headers=host)

    assert res.status_code == 403, res.text
    kept = client.get(f"/restaurants/{restaurant['id']}").json()["hours"]
    assert {h["closes_at"] for h in kept} == {"22:00"}


def test_an_active_manager_can_change_all_three(client, owner_headers, restaurant):
    manager = _member(client, owner_headers, restaurant["id"], "manager")
    base = f"/restaurants/{restaurant['id']}"

    edit = client.patch(base, json={"description": "Nueva carta"}, headers=manager)
    settings = client.post(
        f"{base}/settings", json={"whatsapp_enabled": True}, headers=manager
    )
    hours = client.put(f"{base}/hours", json=HOURS, headers=manager)

    assert edit.status_code == 200, edit.text
    assert settings.status_code == 200, settings.text
    assert hours.status_code == 200, hours.text


def test_hosts_no_longer_reach_the_day_to_day_panel(client, owner_headers, restaurant):
    # Hosts once kept bookings and tables. Every role but manager is now
    # limited to clocking in and out; the full rule is tested in
    # tests/test_staff_clock_in_only.py.
    host = _member(client, owner_headers, restaurant["id"], "host")

    bookings = client.get(f"/reservations/restaurant/{restaurant['id']}", headers=host)
    tables = client.get(f"/restaurants/{restaurant['id']}/tables", headers=host)

    assert bookings.status_code == 403, bookings.text
    assert tables.status_code == 403, tables.text
