"""Tests for the public discovery endpoint."""

from app.core.timezone import default_today


def _signup_takeaway(client, suffix="") -> str:
    """Helper: creates a takeaway bar owner, returns access_token."""
    res = client.post(
        "/takeaway/signup",
        json={
            "business_name": f"Bar Prueba{suffix}",
            "full_name": "Owner Test",
            "email": f"owner{suffix}@example.com",
            "tax_id": "B12345674",
            "password": "TestPass123!",
            "neighborhood": "Old Town",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


def _publish_menu(client, token: str) -> None:
    """Helper: publishes today's daily menu for the authenticated bar."""
    res = client.post(
        "/api/v1/daily-menu",
        json={
            "menu_date": default_today().isoformat(),
            "items": [
                {"name": "Pollo al ajillo", "price": "6.50", "portions_total": 10},
                {"name": "Merluza", "price": "7.50", "portions_total": 8},
            ],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 201, res.text


def test_discovery_returns_bar_with_active_menu(client):
    """A takeaway bar with today's menu appears in discovery results."""
    token = _signup_takeaway(client)
    _publish_menu(client, token)

    res = client.get("/api/v1/discovery")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    bar = data[0]
    assert bar["name"] == "Bar Prueba"
    assert bar["slug"] == "bar-prueba"
    assert bar["dish_count"] == 2
    assert len(bar["dishes"]) <= 3
    assert bar["dishes"][0]["name"] == "Pollo al ajillo"
    assert bar["neighborhood"] == "Old Town"


def test_discovery_excludes_bar_without_menu(client):
    """A takeaway bar with NO menu published today does not appear."""
    _signup_takeaway(client)  # creates bar but does NOT publish menu
    res = client.get("/api/v1/discovery")
    assert res.status_code == 200
    assert res.json() == []


def test_discovery_excludes_reservations_type_restaurant(client, owner_headers):
    """Restaurants with restaurant_type='reservations' are excluded."""
    client.post(
        "/restaurants",
        json={
            "name": "El Reservas",
            "cuisine_type": "spanish",
            "price_range": 2,
            "address": "Test Street 1",
            "city": "Valencia",
            "postal_code": "46001",
            "tax_id": "B12345674",
        },
        headers=owner_headers,
    )
    res = client.get("/api/v1/discovery")
    assert res.status_code == 200
    assert res.json() == []


def test_discovery_no_auth_required(client):
    """Discovery endpoint is fully public — no token needed."""
    res = client.get("/api/v1/discovery")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
