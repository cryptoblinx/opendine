"""The demo endpoints exist only with DEMO_ENABLED and are idempotent."""

import pytest

from app.core.config import settings
from app.models.daily_menu import DailyMenuItem
from app.models.restaurant import Restaurant
from app.models.takeaway_order import TakeawayOrder


@pytest.fixture()
def demo_on(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_ENABLED", True)


def test_every_demo_route_is_hidden_when_disabled(client):
    assert client.post("/api/v1/demo/seed").status_code == 404
    assert client.post("/api/v1/demo/simulate-order").status_code == 404
    assert client.get("/api/v1/demo/start", follow_redirects=False).status_code == 404


def test_seed_creates_the_demo_once_and_signs_in(client, db, demo_on):
    first = client.post("/api/v1/demo/seed")
    second = client.post("/api/v1/demo/seed")

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert first.json()["user"]["email"] == "demo-owner@example.com"
    assert "access_token" in first.headers.get("set-cookie", "")
    restaurants = db.query(Restaurant).filter_by(name="Demo Takeaway").all()
    assert len(restaurants) == 1
    assert db.query(DailyMenuItem).count() == 5
    assert db.query(TakeawayOrder).filter_by(status="picked_up").count() == 3


def test_simulate_order_adds_a_pending_order(client, db, demo_on):
    client.post("/api/v1/demo/seed")

    res = client.post("/api/v1/demo/simulate-order")

    assert res.status_code == 200, res.text
    assert db.query(TakeawayOrder).filter_by(status="pending").count() == 1


def test_start_redirects_to_the_takeaway_dashboard(client, demo_on):
    res = client.get("/api/v1/demo/start", follow_redirects=False)

    assert res.status_code == 302
    assert res.headers["location"].endswith("/takeaway/dashboard")
