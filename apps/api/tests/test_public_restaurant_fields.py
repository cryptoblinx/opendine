"""Public restaurant reads show the restaurant, not the platform's business with it.

GET /restaurants/{id} and GET /restaurants/slug/{slug} need no login, so
anyone can call them for any restaurant. They must not return who owns it,
whether it is approved or which features it has switched on, nor tie it to
its owner's user id.
"""

from app.core.security import create_access_token, hash_password
from app.models.user import User

# Everything the public reads may return. A field added here is shown to anyone.
PUBLIC_FIELDS = {
    "id", "slug", "name", "description", "cuisine_type",
    "price_range", "address", "city", "postal_code", "neighborhood", "country",
    "latitude", "longitude", "phone", "email", "website", "cover_image_url",
    "reservation_policy", "cancellation_policy", "duration_1_2", "duration_3_4",
    "duration_5_plus", "slot_interval_minutes", "restaurant_type", "hours",
    "images", "created_at", "updated_at",
    # The widget needs the zone for "today" and the diner language to open
    # in. No business data.
    "timezone", "currency", "default_locale",
    # Zone choice: the booking page asks "terrace or inside?" and lists the
    # zones the tables have. No business data.
    "diner_zone_choice", "diner_zones",
}  # fmt: skip

# The platform's business with the restaurant, never public. The people who
# run it, its owner and managers, see how it runs.
RUNNING_FIELDS = {
    "owner_id", "approval_status", "is_active", "whatsapp_enabled", "agent_bookings_enabled",
}  # fmt: skip
BUSINESS_FIELDS = RUNNING_FIELDS

# What the booking page and its layout, the takeaway storefront and the
# mobile app read from these two endpoints.
READ_BY_CLIENTS = {
    "id", "slug", "name", "description", "city", "neighborhood", "address",
    "cover_image_url", "images", "hours", "price_range",
    "cuisine_type", "reservation_policy", "cancellation_policy",
    "diner_zone_choice", "diner_zones",
}  # fmt: skip


def _public_reads(client, restaurant) -> dict:
    paths = (
        f"/restaurants/{restaurant['id']}",
        f"/restaurants/slug/{restaurant['slug']}",
    )
    responses = {path: client.get(path) for path in paths}
    for path, res in responses.items():
        assert res.status_code == 200, f"{path}: {res.text}"
    return {path: set(res.json()) for path, res in responses.items()}


def _admin_headers(db) -> dict:
    admin = User(
        email="admin-publico@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Admin Público",
        role="platform_admin",
        is_active=True,
    )
    db.add(admin)
    db.flush()
    token = create_access_token(admin.id, token_version=admin.token_version)
    return {"Authorization": f"Bearer {token}"}


def test_public_reads_return_nothing_beyond_the_public_fields(client, restaurant):
    for path, fields in _public_reads(client, restaurant).items():
        assert fields - PUBLIC_FIELDS == set(), path


def test_public_reads_keep_everything_the_clients_read(client, restaurant):
    for path, fields in _public_reads(client, restaurant).items():
        assert READ_BY_CLIENTS - fields == set(), path


def test_the_owner_still_gets_everything(client, owner_headers, restaurant):
    mine = client.get("/restaurants/me", headers=owner_headers).json()[0]

    assert BUSINESS_FIELDS - set(mine) == set()
    assert "tax_id" in mine


def test_creating_a_restaurant_still_returns_everything(client, owner_headers):
    res = client.post(
        "/restaurants",
        json={
            "name": "Casa Nueva",
            "address": "Calle Nueva 1",
            "city": "Valencia",
            "postal_code": "46001",
            "tax_id": "B12345674",
        },
        headers=owner_headers,
    )

    assert res.status_code == 201, res.text
    assert BUSINESS_FIELDS - set(res.json()) == set()
    assert "tax_id" in res.json()


def test_an_update_returns_what_a_manager_may_see(client, owner_headers, restaurant):
    # A manager can call the update too, so its answer leaves the tax id out.
    res = client.patch(
        f"/restaurants/{restaurant['id']}",
        json={"description": "Cocina de mercado"},
        headers=owner_headers,
    )

    assert res.status_code == 200, res.text
    assert RUNNING_FIELDS - set(res.json()) == set()
    assert "tax_id" not in res.json()


def test_platform_admins_still_get_everything(client, db, restaurant):
    res = client.get("/admin/restaurants", headers=_admin_headers(db))

    assert res.status_code == 200, res.text
    row = next(r for r in res.json()["items"] if r["id"] == restaurant["id"])
    assert BUSINESS_FIELDS - set(row) == set()
    assert "tax_id" in row
