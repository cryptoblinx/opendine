"""Managers get the restaurant panel, and nothing of the owner's business.

Managers keep the panel, and never see the tax id (for a sole trader it is
their personal ID) or anything else that belongs to the owner's business, and
are never sent to onboarding.
The panel finds its restaurant through /restaurants/me, which used to list
only restaurants the user owns, so a manager saw an empty panel.
"""

import pytest

from app.models.restaurant import Restaurant
from tests.hiring import hire

OWNER_ONLY = {"tax_id"}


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
def manager(client, owner_headers, restaurant):
    return _hire(
        client,
        owner_headers,
        restaurant["id"],
        role="manager",
        email="encargada@example.com",
    )


def test_a_manager_finds_the_restaurant_they_manage(client, restaurant, manager):
    _, headers = manager

    res = client.get("/restaurants/me", headers=headers)

    assert res.status_code == 200, res.text
    assert [(r["id"], r["name"]) for r in res.json()] == [
        (restaurant["id"], restaurant["name"])
    ]


def test_a_manager_never_sees_the_tax_id(client, manager):
    _, headers = manager

    (managed,) = client.get("/restaurants/me", headers=headers).json()

    assert OWNER_ONLY.isdisjoint(managed), sorted(OWNER_ONLY & set(managed))


def test_the_owner_still_sees_the_tax_id(client, owner_headers, restaurant, manager):
    (owned,) = client.get("/restaurants/me", headers=owner_headers).json()

    assert OWNER_ONLY <= set(owned)
    assert owned["tax_id"] is not None


def test_the_product_filter_applies_to_managed_restaurants(client, restaurant, manager):
    _, headers = manager

    reservations = client.get(
        "/restaurants/me", params={"restaurant_type": "reservations"}, headers=headers
    )
    takeaway = client.get(
        "/restaurants/me", params={"restaurant_type": "takeaway"}, headers=headers
    )

    assert [r["id"] for r in reservations.json()] == [restaurant["id"]]
    assert takeaway.json() == []


def test_a_server_finds_no_restaurant(client, owner_headers, restaurant):
    _, server = _hire(
        client,
        owner_headers,
        restaurant["id"],
        role="server",
        email="camarero@example.com",
    )

    assert client.get("/restaurants/me", headers=server).json() == []


def test_a_removed_manager_finds_no_restaurant(
    client, owner_headers, restaurant, manager
):
    # A restaurant must keep an active manager, so another is hired first.
    _hire(
        client,
        owner_headers,
        restaurant["id"],
        role="manager",
        email="otra@example.com",
    )
    staff_id, headers = manager
    removed = client.delete(
        f"/restaurants/{restaurant['id']}/staff/{staff_id}", headers=owner_headers
    )
    assert removed.status_code == 204, removed.text

    assert client.get("/restaurants/me", headers=headers).json() == []


def test_saving_the_restaurant_reveals_nothing_owner_only(client, restaurant, manager):
    _, headers = manager

    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"phone": "+34 600 000 000"},
        headers=headers,
    )

    assert res.status_code == 200, res.text
    assert OWNER_ONLY.isdisjoint(res.json()), sorted(OWNER_ONLY & set(res.json()))


def test_a_manager_cannot_change_the_tax_id(client, db, restaurant, manager):
    # Managers never see the tax id, so they must not overwrite it blind.
    _, headers = manager
    before = db.get(Restaurant, restaurant["id"]).tax_id

    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"tax_id": "B76543214"},
        headers=headers,
    )

    assert res.status_code == 403, res.text
    db.expire_all()
    assert db.get(Restaurant, restaurant["id"]).tax_id == before


def test_a_manager_saving_with_a_blank_tax_id_leaves_it_alone(
    client, db, restaurant, manager
):
    # The settings form sends a blank tax id as null; a manager's is always blank.
    _, headers = manager
    before = db.get(Restaurant, restaurant["id"]).tax_id

    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"tax_id": None, "phone": "+34 600 000 001"},
        headers=headers,
    )

    assert res.status_code == 200, res.text
    db.expire_all()
    assert db.get(Restaurant, restaurant["id"]).tax_id == before


def test_the_owner_can_still_correct_the_tax_id(client, db, owner_headers, restaurant):
    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"tax_id": "B76543214"},
        headers=owner_headers,
    )

    assert res.status_code == 200, res.text
    db.expire_all()
    assert db.get(Restaurant, restaurant["id"]).tax_id == "B76543214"
