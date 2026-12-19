"""
Tests for the per-restaurant settings endpoints backing the WhatsApp dashboard.

The owner dashboard (apps/web/src/app/(dashboard)/whatsapp/page.tsx) calls
GET/POST /restaurants/{id}/settings. Both routes were missing entirely, so the
WhatsApp toggle was inert in production.
"""

from app.models.whatsapp import WhatsAppNumber


SECOND_OWNER = {
    "email": "rival-owner@example.com",
    "password": "TestPass123!",
    "full_name": "Rival Owner",
    "role": "restaurant_admin",
}


def _other_owner_headers(client) -> dict:
    res = client.post("/auth/register", json=SECOND_OWNER)
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


# ─── Read ─────────────────────────────────────────────────────────────────────


class TestGetSettings:
    def test_defaults_to_disabled_with_no_number(
        self, client, restaurant, owner_headers
    ):
        """A fresh restaurant reports WhatsApp off and no provisioned number."""
        res = client.get(
            f"/restaurants/{restaurant['id']}/settings", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        body = res.json()
        assert body["whatsapp_enabled"] is False
        assert body["whatsapp_number"] is None

    def test_returns_provisioned_number(self, client, db, restaurant, owner_headers):
        """An active whatsapp_numbers row surfaces as whatsapp_number."""
        db.add(
            WhatsAppNumber(
                restaurant_id=restaurant["id"],
                phone_number="+14155238886",
                is_active=True,
            )
        )
        db.commit()

        res = client.get(
            f"/restaurants/{restaurant['id']}/settings", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_number"] == "+14155238886"

    def test_ignores_inactive_number(self, client, db, restaurant, owner_headers):
        """An inactive number must not be reported as provisioned.

        The webhook only routes on is_active=True, so surfacing an inactive
        number would tell the owner they are reachable when they are not.
        """
        db.add(
            WhatsAppNumber(
                restaurant_id=restaurant["id"],
                phone_number="+14155238886",
                is_active=False,
            )
        )
        db.commit()

        res = client.get(
            f"/restaurants/{restaurant['id']}/settings", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_number"] is None

    def test_requires_authentication(self, client, restaurant):
        res = client.get(f"/restaurants/{restaurant['id']}/settings")
        assert res.status_code == 401

    def test_rejects_non_owner(self, client, restaurant):
        """A different restaurant_admin cannot read another tenant's settings."""
        res = client.get(
            f"/restaurants/{restaurant['id']}/settings",
            headers=_other_owner_headers(client),
        )
        assert res.status_code == 403

    def test_unknown_restaurant_returns_404(self, client, owner_headers):
        res = client.get(
            "/restaurants/00000000-0000-0000-0000-000000000000/settings",
            headers=owner_headers,
        )
        assert res.status_code == 404


# ─── Write ────────────────────────────────────────────────────────────────────


class TestPostSettings:
    def test_enables_whatsapp(self, client, restaurant, owner_headers):
        res = client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": True},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_enabled"] is True

        # Persisted, not just echoed back.
        follow_up = client.get(
            f"/restaurants/{restaurant['id']}/settings", headers=owner_headers
        )
        assert follow_up.json()["whatsapp_enabled"] is True

    def test_disables_whatsapp(self, client, restaurant, owner_headers):
        client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": True},
            headers=owner_headers,
        )

        res = client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": False},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_enabled"] is False

        follow_up = client.get(
            f"/restaurants/{restaurant['id']}/settings", headers=owner_headers
        )
        assert follow_up.json()["whatsapp_enabled"] is False

    def test_omitted_field_leaves_value_untouched(
        self, client, restaurant, owner_headers
    ):
        """An empty payload must not silently switch WhatsApp off."""
        client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": True},
            headers=owner_headers,
        )

        res = client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={},
            headers=owner_headers,
        )

        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_enabled"] is True

    def test_requires_authentication(self, client, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": True},
        )
        assert res.status_code == 401

    def test_rejects_non_owner(self, client, db, restaurant):
        """A different restaurant_admin cannot flip another tenant's WhatsApp."""
        from app.models.restaurant import Restaurant

        res = client.post(
            f"/restaurants/{restaurant['id']}/settings",
            json={"whatsapp_enabled": True},
            headers=_other_owner_headers(client),
        )

        assert res.status_code == 403
        db.expire_all()
        assert db.get(Restaurant, restaurant["id"]).whatsapp_enabled is False

    def test_unknown_restaurant_returns_404(self, client, owner_headers):
        res = client.post(
            "/restaurants/00000000-0000-0000-0000-000000000000/settings",
            json={"whatsapp_enabled": True},
            headers=owner_headers,
        )
        assert res.status_code == 404
