"""
Reservations and takeaway ("takeaway") are separate products, chosen at signup.

An owner can hold one restaurant of each type. The takeaway endpoints used to
act on the owner's FIRST restaurant of any type, so an owner with both could
publish today's menu onto the reservations restaurant, or have the order
screen read the wrong bar's orders.
"""

from datetime import date

from app.models.restaurant import Restaurant

TAKEAWAY_BAR = {
    "name": "Bar Takeaway",
    "cuisine_type": "spanish",
    "price_range": 1,
    "address": "Test Street 2",
    "city": "Valencia",
    "postal_code": "46002",
    "tax_id": "B12345674",
    "restaurant_type": "takeaway",
}

MENU = {
    "menu_date": date.today().isoformat(),
    "items": [{"name": "Lentejas", "price": "8.50", "portions_total": 10}],
}


def _create_takeaway_bar(client, owner_headers) -> dict:
    res = client.post("/restaurants", json=TAKEAWAY_BAR, headers=owner_headers)
    assert res.status_code == 201, res.text
    return res.json()


class TestTakeawayEndpointsUseTheTakeawayRestaurant:
    def test_menu_is_published_to_the_takeaway_bar_not_the_reservations_one(
        self, client, db, restaurant, owner_headers
    ):
        # `restaurant` (reservations) is created first, so "first restaurant of
        # any type" would pick it — which is exactly the old bug.
        bar = _create_takeaway_bar(client, owner_headers)

        res = client.post("/api/v1/daily-menu", json=MENU, headers=owner_headers)

        assert res.status_code == 201, res.text
        assert res.json()["restaurant_id"] == bar["id"]
        assert res.json()["restaurant_id"] != restaurant["id"]

    def test_order_screen_reads_the_takeaway_bar(
        self, client, restaurant, owner_headers
    ):
        _create_takeaway_bar(client, owner_headers)

        res = client.get("/api/v1/takeaway-orders", headers=owner_headers)

        assert res.status_code == 200, res.text

    def test_reservations_only_owner_has_no_takeaway_panel(
        self, client, restaurant, owner_headers
    ):
        menu = client.post("/api/v1/daily-menu", json=MENU, headers=owner_headers)
        orders = client.get("/api/v1/takeaway-orders", headers=owner_headers)

        assert menu.status_code == 404
        assert orders.status_code == 404


class TestRestaurantTypeIsOneOfTheTwoProducts:
    def test_unknown_type_is_refused(self, client, owner_headers):
        res = client.post(
            "/restaurants",
            json={**TAKEAWAY_BAR, "restaurant_type": "delivery"},
            headers=owner_headers,
        )
        assert res.status_code == 422

    def test_default_is_reservations(self, client, db, restaurant):
        assert db.get(Restaurant, restaurant["id"]).restaurant_type == "reservations"
