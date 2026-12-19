"""A restaurant's tax id: optional, normalised, and never public.

A sole trader's tax id can be a personal id number, so it is personal data: it
must never appear on the public restaurant endpoints, which anyone can call.
The owner and platform admins can read it, and once set it can be replaced but
never removed.

Restaurants without one must keep working, so updates never require it.
"""

import pytest

from app.core.security import create_access_token, hash_password
from app.models.restaurant import Restaurant, RestaurantStaff
from app.models.user import User

VALID_CIF = "B12345674"
OTHER_VALID_CIF = "A28015865"

TAKEAWAY_SIGNUP = {
    "business_name": "Bar Fiscal",
    "full_name": "Dueña Fiscal",
    "email": "fiscal@example.com",
    "password": "Password123!",
}

NEW_RESTAURANT = {
    "name": "Restaurante Fiscal",
    "cuisine_type": "spanish",
    "price_range": 2,
    "address": "Calle Fiscal 1",
    "city": "Valencia",
    "postal_code": "46001",
}


def _refused_field(res) -> str:
    """The body field a 422 complains about, so a test fails for the right reason."""
    assert res.status_code == 422, res.text
    return res.json()["detail"][0]["loc"][-1]


def _create(client, headers, tax_id: str = VALID_CIF) -> dict:
    res = client.post(
        "/restaurants", json={**NEW_RESTAURANT, "tax_id": tax_id}, headers=headers
    )
    assert res.status_code == 201, res.text
    return res.json()


def _admin_headers(db) -> dict:
    admin = User(
        email="admin-fiscal@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Admin Fiscal",
        role="platform_admin",
        is_active=True,
    )
    db.add(admin)
    db.flush()
    token = create_access_token(admin.id, token_version=admin.token_version)
    return {"Authorization": f"Bearer {token}"}


def _staff_headers(db, restaurant_id: str, *, still_employed: bool) -> dict:
    member = User(
        email=f"manager-{still_employed}@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Gerente Fiscal",
        role="diner",
        is_active=True,
    )
    db.add(member)
    db.flush()
    db.add(
        RestaurantStaff(
            restaurant_id=restaurant_id,
            user_id=member.id,
            role="manager",
            is_active=still_employed,
        )
    )
    db.flush()
    token = create_access_token(member.id, token_version=member.token_version)
    return {"Authorization": f"Bearer {token}"}


class TestTakeawaySignup:
    def test_is_accepted_without_a_tax_id(self, client, db):
        res = client.post("/takeaway/signup", json=TAKEAWAY_SIGNUP)

        assert res.status_code == 201, res.text
        bar = db.query(Restaurant).filter_by(slug="bar-fiscal").one()
        assert bar.tax_id is None

    def test_is_refused_with_an_invalid_tax_id_and_creates_no_account(self, client, db):
        res = client.post("/takeaway/signup", json={**TAKEAWAY_SIGNUP, "tax_id": "B#1"})

        assert _refused_field(res) == "tax_id"
        assert db.query(User).filter_by(email=TAKEAWAY_SIGNUP["email"]).first() is None

    def test_stores_the_normalised_tax_id(self, client, db):
        res = client.post(
            "/takeaway/signup", json={**TAKEAWAY_SIGNUP, "tax_id": " b-1234567 4 "}
        )

        assert res.status_code == 201, res.text
        bar = db.query(Restaurant).filter_by(slug="bar-fiscal").one()
        assert bar.tax_id == "B12345674"


class TestReservationsRestaurantCreation:
    def test_is_accepted_without_a_tax_id(self, client, db, owner_headers):
        res = client.post("/restaurants", json=NEW_RESTAURANT, headers=owner_headers)

        assert res.status_code == 201, res.text
        assert res.json()["tax_id"] is None

    def test_is_refused_with_an_invalid_tax_id(self, client, db, owner_headers):
        res = client.post(
            "/restaurants",
            json={**NEW_RESTAURANT, "tax_id": "1"},
            headers=owner_headers,
        )

        assert _refused_field(res) == "tax_id"
        assert (
            db.query(Restaurant).filter_by(name=NEW_RESTAURANT["name"]).first() is None
        )

    def test_stores_the_normalised_tax_id(self, client, db, owner_headers):
        created = _create(client, owner_headers, tax_id="12.345.678-z")

        assert created["tax_id"] == "12345678Z"
        assert db.get(Restaurant, created["id"]).tax_id == "12345678Z"

    def test_account_signup_does_not_ask_for_one(self, client):
        # Diners sign up through the same endpoint, so the tax id is asked for
        # when the restaurant is created, not when the account is.
        res = client.post(
            "/auth/register",
            json={
                "email": "sin-cif@example.com",
                "password": "TestPass123!",
                "full_name": "Sin CIF",
                "role": "restaurant_admin",
            },
        )

        assert res.status_code == 201, res.text


class TestWhoCanSeeIt:
    def test_public_restaurant_reads_do_not_include_it(self, client, owner_headers):
        created = _create(client, owner_headers)

        for path in (
            f"/restaurants/{created['id']}",
            f"/restaurants/slug/{created['slug']}",
        ):
            res = client.get(path)
            assert res.status_code == 200, res.text
            assert "tax_id" not in res.json(), path

    def test_the_public_listing_does_not_include_it(self, client, owner_headers):
        created = _create(client, owner_headers)

        res = client.get("/restaurants", params={"search": NEW_RESTAURANT["name"]})

        assert res.status_code == 200, res.text
        listed = [r for r in res.json()["items"] if r["id"] == created["id"]]
        assert listed, "the new restaurant should be listed"
        assert "tax_id" not in listed[0]

    def test_the_owner_sees_it(self, client, owner_headers):
        _create(client, owner_headers)

        res = client.get("/restaurants/me", headers=owner_headers)

        assert res.status_code == 200, res.text
        assert res.json()[0]["tax_id"] == VALID_CIF

    def test_a_platform_admin_sees_it(self, client, db, owner_headers):
        created = _create(client, owner_headers)

        res = client.get("/admin/restaurants", headers=_admin_headers(db))

        assert res.status_code == 200, res.text
        row = next(r for r in res.json()["items"] if r["id"] == created["id"])
        assert row["tax_id"] == VALID_CIF

    @pytest.mark.parametrize("still_employed", [True, False])
    def test_managers_do_not_get_it_back_from_an_update(
        self, client, db, owner_headers, still_employed
    ):
        # A manager may update the restaurant, and an empty update returns the
        # whole restaurant, so it must leave the tax id out. A removed manager
        # gets a 403, which keeps it from them just as well.
        created = _create(client, owner_headers)
        headers = _staff_headers(db, created["id"], still_employed=still_employed)

        res = client.patch(f"/restaurants/{created['id']}", json={}, headers=headers)

        assert res.status_code in (200, 403), res.text
        assert VALID_CIF not in res.text


class TestChangingIt:
    def test_the_owner_can_replace_it(self, client, db, owner_headers):
        created = _create(client, owner_headers)

        res = client.patch(
            f"/restaurants/{created['id']}",
            json={"tax_id": "a28015865"},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        mine = client.get("/restaurants/me", headers=owner_headers).json()
        assert mine[0]["tax_id"] == OTHER_VALID_CIF
        assert db.get(Restaurant, created["id"]).tax_id == OTHER_VALID_CIF

    def test_an_invalid_replacement_is_refused_and_the_old_one_kept(
        self, client, db, owner_headers
    ):
        created = _create(client, owner_headers)

        res = client.patch(
            f"/restaurants/{created['id']}",
            json={"tax_id": "A2801586@"},
            headers=owner_headers,
        )

        assert _refused_field(res) == "tax_id"
        assert db.get(Restaurant, created["id"]).tax_id == VALID_CIF

    def test_the_owner_cannot_remove_it(self, client, db, owner_headers):
        created = _create(client, owner_headers)

        blank = client.patch(
            f"/restaurants/{created['id']}", json={"tax_id": ""}, headers=owner_headers
        )
        null = client.patch(
            f"/restaurants/{created['id']}",
            json={"tax_id": None},
            headers=owner_headers,
        )

        assert _refused_field(blank) == "tax_id"
        assert null.status_code == 200, null.text
        assert db.get(Restaurant, created["id"]).tax_id == VALID_CIF

    def test_an_admin_cannot_remove_it(self, client, db, owner_headers):
        created = _create(client, owner_headers)

        res = client.patch(
            f"/admin/restaurants/{created['id']}",
            json={"tax_id": None},
            headers=_admin_headers(db),
        )

        assert res.status_code == 200, res.text
        assert db.get(Restaurant, created["id"]).tax_id == VALID_CIF

    def test_other_edits_leave_it_alone(self, client, db, owner_headers):
        created = _create(client, owner_headers)

        res = client.patch(
            f"/restaurants/{created['id']}",
            json={"name": "Otro Nombre"},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        assert db.get(Restaurant, created["id"]).tax_id == VALID_CIF

    def test_a_restaurant_from_before_the_field_can_still_be_edited(
        self, client, db, owner_headers
    ):
        owner_id = client.get("/auth/me", headers=owner_headers).json()["id"]
        legacy = Restaurant(
            owner_id=owner_id,
            slug="restaurante-antiguo",
            name="Restaurante Antiguo",
            address="Calle Vieja 1",
            city="Valencia",
            postal_code="46001",
            approval_status="approved",
        )
        db.add(legacy)
        db.flush()

        res = client.patch(
            f"/restaurants/{legacy.id}",
            json={"name": "Restaurante Renovado", "tax_id": None},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        assert res.json()["name"] == "Restaurante Renovado"
        assert db.get(Restaurant, legacy.id).tax_id is None
