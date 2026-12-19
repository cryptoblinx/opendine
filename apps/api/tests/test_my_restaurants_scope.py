"""`/restaurants/me` must be able to answer "which of MY restaurants are X".

The takeaway dashboard rendered for an owner who had no takeaway bar: its shell and
header read `/restaurants/me` — every restaurant, unfiltered — and took `[0]`,
so a reservations restaurant supplied the name while every typed endpoint
beneath it (`/orders/stats`, `/api/v1/daily-menu/today`, `/takeaway/orders/*`)
correctly returned 404. The page looked functional and was entirely empty.

The endpoint could not express the question the caller actually had, so the
caller asked a broader one and guessed. These pin the narrower question.
"""

from app.models.restaurant import Restaurant


def _add_takeaway(db, owner_id: str, name: str, slug: str) -> Restaurant:
    restaurant = Restaurant(
        owner_id=owner_id,
        slug=slug,
        name=name,
        cuisine_type="other",
        price_range=1,
        address="",
        city="",
        postal_code="",
        approval_status="approved",
        restaurant_type="takeaway",
        is_active=True,
    )
    db.add(restaurant)
    db.flush()
    return restaurant


class TestMyRestaurantsTypeFilter:
    def test_unfiltered_still_returns_everything(
        self, client, owner_headers, restaurant
    ):
        """The parameter is additive; existing callers must not change meaning."""
        res = client.get("/restaurants/me", headers=owner_headers)

        assert res.status_code == 200, res.text
        assert len(res.json()) == 1

    def test_takeaway_filter_excludes_a_reservations_restaurant(
        self, client, owner_headers, restaurant
    ):
        """The reported bug, at the data layer: this owner has no takeaway bar,
        and the dashboard gate reads exactly this emptiness."""
        res = client.get(
            "/restaurants/me?restaurant_type=takeaway", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        assert res.json() == []

    def test_takeaway_filter_selects_rather_than_merely_excluding(
        self, client, db, owner_headers, restaurant
    ):
        """A filter that returned nothing at all would pass the test above.

        `restaurant` (reservations) is created first and the query orders by
        name, so an unfiltered caller taking `[0]` gets whichever sorts first —
        the ordering dependence that made the original bug intermittent to
        reproduce.
        """
        owner_id = db.query(Restaurant).first().owner_id
        _add_takeaway(db, owner_id, "Bar Para Takeaway", "bar-takeaway")

        res = client.get(
            "/restaurants/me?restaurant_type=takeaway", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        body = res.json()
        assert [r["name"] for r in body] == ["Bar Para Takeaway"]
        assert body[0]["restaurant_type"] == "takeaway"

    def test_reservations_filter_excludes_a_takeaway_bar(
        self, client, db, owner_headers, restaurant
    ):
        owner_id = db.query(Restaurant).first().owner_id
        _add_takeaway(db, owner_id, "Bar Para Takeaway", "bar-takeaway-2")

        res = client.get(
            "/restaurants/me?restaurant_type=reservations", headers=owner_headers
        )

        assert res.status_code == 200, res.text
        assert all(r["restaurant_type"] == "reservations" for r in res.json())

    def test_an_unknown_type_is_rejected_not_silently_empty(
        self, client, owner_headers, restaurant
    ):
        """A typo must not read as "this owner has no such product".

        The dashboard redirects away on an empty list, so a silently-accepted
        bad value would lock real owners out of their own dashboard — turning a
        client typo into a lockout instead of an error.
        """
        res = client.get(
            "/restaurants/me?restaurant_type=takeawayy", headers=owner_headers
        )

        assert res.status_code == 422

    def test_filter_requires_auth(self, client):
        assert client.get("/restaurants/me?restaurant_type=takeaway").status_code == 401
