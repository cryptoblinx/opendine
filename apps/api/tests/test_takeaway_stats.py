"""Tests for GET /orders/stats."""


def _signup_takeaway(client, suffix="") -> str:
    """Helper: creates a takeaway bar owner, returns access_token."""
    res = client.post(
        "/takeaway/signup",
        json={
            "business_name": f"Bar Estadisticas{suffix}",
            "full_name": "Stats Owner",
            "email": f"statsowner{suffix}@example.com",
            "tax_id": "B12345674",
            "password": "TestPass123!",
            "neighborhood": "Old Town",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestOrderStats:
    def test_stats_requires_auth(self, client):
        res = client.get("/orders/stats")
        assert res.status_code == 401

    def test_stats_returns_structure_for_takeaway_owner(self, client):
        token = _signup_takeaway(client)
        res = client.get("/orders/stats", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        assert "order_count" in data
        assert "revenue" in data
        assert "avg_ticket" in data
        assert "top_dishes" in data
        assert "daily_revenue" in data

    def test_stats_defaults_to_today(self, client):
        token = _signup_takeaway(client, suffix="2")
        res = client.get("/orders/stats", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        # daily_revenue should contain exactly one entry (the current UTC day)
        assert len(data["daily_revenue"]) == 1
        # date is in ISO format YYYY-MM-DD
        assert len(data["daily_revenue"][0]["date"]) == 10

    def test_stats_accepts_date_range(self, client):
        token = _signup_takeaway(client, suffix="3")
        res = client.get(
            "/orders/stats",
            params={"from": "2026-06-01", "to": "2026-06-07"},
            headers=_auth(token),
        )
        assert res.status_code == 200
        data = res.json()
        assert data["order_count"] == 0
        assert data["revenue"] == "0.00"
        assert data["avg_ticket"] == "0.00"
        assert data["top_dishes"] == []
        # 7 days in range
        assert len(data["daily_revenue"]) == 7
        assert data["daily_revenue"][0]["date"] == "2026-06-01"
        assert data["daily_revenue"][-1]["date"] == "2026-06-07"

    def test_stats_rejects_invalid_date(self, client):
        token = _signup_takeaway(client, suffix="4")
        res = client.get(
            "/orders/stats",
            params={"from": "not-a-date"},
            headers=_auth(token),
        )
        assert res.status_code == 422

    def test_stats_404_for_non_takeaway_owner(self, client, owner_headers):
        """A regular restaurant_admin (reservations type) gets 404."""
        res = client.get("/orders/stats", headers=owner_headers)
        assert res.status_code == 404
