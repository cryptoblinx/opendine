"""
Tests for review CRUD: create, list, stats, update visibility.
"""

# ─── POST /restaurants/{id}/reviews ───────────────────────────────────────────


class TestCreateReview:
    def test_create_review_success(self, client, diner_headers, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 5, "comment": "Excelente comida!"},
            headers=diner_headers,
        )
        assert res.status_code == 201, res.text
        body = res.json()
        assert body["rating"] == 5
        assert body["comment"] == "Excelente comida!"
        assert body["restaurant_id"] == restaurant["id"]
        assert body["is_visible"] is True  # reviews are visible by default

    def test_create_review_without_comment(self, client, diner_headers, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 4},
            headers=diner_headers,
        )
        assert res.status_code == 201
        assert res.json()["rating"] == 4
        assert res.json()["comment"] is None

    def test_create_review_requires_auth(self, client, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 3},
        )
        assert res.status_code in (401, 403)

    def test_duplicate_review_returns_409(self, client, diner_headers, restaurant):
        """A user can only review a restaurant once."""
        client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 5},
            headers=diner_headers,
        )
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 3},
            headers=diner_headers,
        )
        assert res.status_code == 409

    def test_rating_out_of_range_returns_422(self, client, diner_headers, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 6},  # max is 5
            headers=diner_headers,
        )
        assert res.status_code == 422

    def test_rating_zero_returns_422(self, client, diner_headers, restaurant):
        res = client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 0},  # min is 1
            headers=diner_headers,
        )
        assert res.status_code == 422


# ─── GET /restaurants/{id}/reviews ────────────────────────────────────────────


class TestListReviews:
    def _post_review(self, client, headers, restaurant_id, rating=5, comment=None):
        return client.post(
            f"/restaurants/{restaurant_id}/reviews",
            json={"rating": rating, **({"comment": comment} if comment else {})},
            headers=headers,
        )

    def test_list_reviews_public(self, client, diner_headers, restaurant):
        self._post_review(
            client, diner_headers, restaurant["id"], rating=4, comment="Bien"
        )
        res = client.get(f"/restaurants/{restaurant['id']}/reviews")
        assert res.status_code == 200
        reviews = res.json()
        assert len(reviews) == 1
        assert reviews[0]["rating"] == 4

    def test_empty_list_for_unreviewed_restaurant(self, client, restaurant):
        res = client.get(f"/restaurants/{restaurant['id']}/reviews")
        assert res.status_code == 200
        assert res.json() == []

    def test_hidden_reviews_excluded_from_public(
        self, client, diner_headers, owner_headers, restaurant
    ):
        """Public listing must not show hidden reviews."""
        # Create a review
        review_res = self._post_review(
            client, diner_headers, restaurant["id"], rating=2
        )
        review_id = review_res.json()["id"]

        # Hide it (restaurant owner action)
        client.patch(
            f"/reviews/{review_id}",
            json={"is_visible": False},
            headers=owner_headers,
        )

        # Public should see 0 reviews
        res = client.get(f"/restaurants/{restaurant['id']}/reviews")
        assert res.status_code == 200
        assert res.json() == []

    def test_include_hidden_requires_restaurant_access(
        self, client, diner_headers, restaurant
    ):
        """Diners cannot use include_hidden=true for someone else's restaurant."""
        res = client.get(
            f"/restaurants/{restaurant['id']}/reviews?include_hidden=true",
            headers=diner_headers,
        )
        assert res.status_code in (401, 403)

    def test_include_hidden_without_a_login_is_refused(self, client, restaurant):
        """Hidden reviews need a login. Without one this used to answer 500."""
        res = client.get(f"/restaurants/{restaurant['id']}/reviews?include_hidden=true")
        assert res.status_code == 401, res.text


# ─── GET /restaurants/{id}/reviews/stats ──────────────────────────────────────


class TestReviewStats:
    def test_stats_empty_restaurant(self, client, restaurant):
        res = client.get(f"/restaurants/{restaurant['id']}/reviews/stats")
        assert res.status_code == 200
        body = res.json()
        assert body["count"] == 0
        assert body["average"] == 0
        assert body["distribution"] == {"1": 0, "2": 0, "3": 0, "4": 0, "5": 0}

    def test_stats_with_reviews(self, client, restaurant):
        """
        Two reviewers: ratings 4 and 2 → average 3.0, distribution {4:1, 2:1}.
        """
        reviewer1 = client.post(
            "/auth/register",
            json={
                "email": "rev1@example.com",
                "password": "TestPass123!",
                "full_name": "Rev1",
                "role": "diner",
            },
        )
        rev1_headers = {"Authorization": f"Bearer {reviewer1.json()['access_token']}"}

        reviewer2 = client.post(
            "/auth/register",
            json={
                "email": "rev2@example.com",
                "password": "TestPass123!",
                "full_name": "Rev2",
                "role": "diner",
            },
        )
        rev2_headers = {"Authorization": f"Bearer {reviewer2.json()['access_token']}"}

        client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 4},
            headers=rev1_headers,
        )
        client.post(
            f"/restaurants/{restaurant['id']}/reviews",
            json={"rating": 2},
            headers=rev2_headers,
        )

        res = client.get(f"/restaurants/{restaurant['id']}/reviews/stats")
        assert res.status_code == 200
        body = res.json()
        assert body["count"] == 2
        assert body["average"] == 3.0
        assert body["distribution"]["4"] == 1 or body["distribution"][4] == 1
        assert body["distribution"]["2"] == 1 or body["distribution"][2] == 1


# ─── PATCH /reviews/{id} ──────────────────────────────────────────────────────


class TestUpdateReview:
    def _create_review(self, client, headers, restaurant_id, rating=5):
        return client.post(
            f"/restaurants/{restaurant_id}/reviews",
            json={"rating": rating, "comment": "Original comment"},
            headers=headers,
        ).json()

    def test_author_can_update_comment(self, client, diner_headers, restaurant):
        review = self._create_review(client, diner_headers, restaurant["id"])
        res = client.patch(
            f"/reviews/{review['id']}",
            json={"comment": "Updated comment"},
            headers=diner_headers,
        )
        assert res.status_code == 200
        assert res.json()["comment"] == "Updated comment"

    def test_author_can_update_rating(self, client, diner_headers, restaurant):
        review = self._create_review(client, diner_headers, restaurant["id"])
        res = client.patch(
            f"/reviews/{review['id']}",
            json={"rating": 3},
            headers=diner_headers,
        )
        assert res.status_code == 200
        assert res.json()["rating"] == 3

    def test_restaurant_owner_can_hide_review(
        self, client, diner_headers, owner_headers, restaurant
    ):
        review = self._create_review(client, diner_headers, restaurant["id"])
        res = client.patch(
            f"/reviews/{review['id']}",
            json={"is_visible": False},
            headers=owner_headers,
        )
        assert res.status_code == 200
        assert res.json()["is_visible"] is False

    def test_restaurant_owner_can_unhide_review(
        self, client, diner_headers, owner_headers, restaurant
    ):
        review = self._create_review(client, diner_headers, restaurant["id"])
        # Hide it first
        client.patch(
            f"/reviews/{review['id']}",
            json={"is_visible": False},
            headers=owner_headers,
        )
        # Unhide
        res = client.patch(
            f"/reviews/{review['id']}",
            json={"is_visible": True},
            headers=owner_headers,
        )
        assert res.status_code == 200
        assert res.json()["is_visible"] is True

    def test_non_author_cannot_edit_comment(
        self, client, diner_headers, owner_headers, restaurant
    ):
        """Restaurant owner cannot edit the review content — only visibility."""
        review = self._create_review(client, diner_headers, restaurant["id"])
        res = client.patch(
            f"/reviews/{review['id']}",
            json={"comment": "Changed by owner"},
            headers=owner_headers,
        )
        assert res.status_code in (401, 403)

    def test_update_nonexistent_review_returns_404(self, client, diner_headers):
        res = client.patch(
            "/reviews/00000000-0000-0000-0000-000000000000",
            json={"rating": 3},
            headers=diner_headers,
        )
        assert res.status_code == 404
