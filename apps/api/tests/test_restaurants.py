"""Tests for restaurant creation and management."""

BASE_PAYLOAD = {
    "name": "Test Garden",
    "cuisine_type": "mediterranean",
    "price_range": 2,
    "address": "Calle Mayor 1",
    "city": "Valencia",
    "postal_code": "46001",
    "tax_id": "B12345674",
}


class TestRestaurantCreation:
    def test_create_restaurant_auto_approved(self, client, owner_headers):
        """New restaurants must be auto-approved so the booking widget is immediately usable."""
        res = client.post("/restaurants", json=BASE_PAYLOAD, headers=owner_headers)
        assert res.status_code == 201, res.text
        data = res.json()
        assert data["approval_status"] == "approved", (
            f"Expected 'approved', got '{data['approval_status']}'. "
            "New restaurants must be auto-approved."
        )
        # Round-trip: verify the value actually persisted (not just serializer-level).
        # Read back through the owner's own list: the public read does not show
        # approval status.
        mine = client.get("/restaurants/me", headers=owner_headers)
        assert mine.status_code == 200
        row = next(r for r in mine.json() if r["id"] == data["id"])
        assert row["approval_status"] == "approved"

    def test_create_restaurant_slug_generated(self, client, owner_headers):
        """Slug is auto-generated from the restaurant name."""
        res = client.post(
            "/restaurants",
            json={
                "name": "Demo Bistro",
                "cuisine_type": "spanish",
                "price_range": 3,
                "address": "Calle Falsa 42",
                "city": "Valencia",
                "postal_code": "46005",
                "tax_id": "B12345674",
            },
            headers=owner_headers,
        )
        assert res.status_code == 201, res.text
        assert res.json()["slug"] == "demo-bistro"

    def test_duplicate_slug_gets_suffix(self, client, owner_headers):
        """Two restaurants with the same name get unique slugs."""
        payload = {
            "name": "Test Bar",
            "cuisine_type": "tapas",
            "price_range": 1,
            "address": "Test Street 1",
            "city": "Valencia",
            "postal_code": "46001",
            "tax_id": "B12345674",
        }
        r1 = client.post("/restaurants", json=payload, headers=owner_headers)
        assert r1.status_code == 201
        r2 = client.post("/restaurants", json=payload, headers=owner_headers)
        assert r2.status_code == 201
        assert r1.json()["slug"] != r2.json()["slug"]
        assert r2.json()["slug"] == "test-bar-1"


class TestWhatsappConciergeToggle:
    def test_owner_can_toggle_whatsapp_enabled(self, client, owner_headers, restaurant):
        """Restaurant owner can enable and disable the AI concierge via PATCH."""
        rid = restaurant["id"]

        # Enable
        res = client.patch(
            f"/restaurants/{rid}",
            json={"whatsapp_enabled": True},
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_enabled"] is True

        # Disable
        res = client.patch(
            f"/restaurants/{rid}",
            json={"whatsapp_enabled": False},
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        assert res.json()["whatsapp_enabled"] is False

    def test_whatsapp_enabled_in_get_response(self, client, owner_headers, restaurant):
        """GET /restaurants/me returns whatsapp_enabled field."""
        res = client.get("/restaurants/me", headers=owner_headers)
        assert res.status_code == 200, res.text
        data = res.json()
        assert isinstance(data, list) and len(data) > 0
        assert "whatsapp_enabled" in data[0]
        assert isinstance(data[0]["whatsapp_enabled"], bool)
