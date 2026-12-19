"""The admin overview counts only live accounts.

Seed data, tests and demos are retired by deactivating their users rather than
deleting rows, so a count over every row reported 26 restaurants, 57 users and
45 bookings on a platform with three real sign-ups. The overview must count
active users, and restaurants — and their bookings — only while the owner is
active.
"""

from datetime import date, time

import pytest

from app.core.security import create_access_token, hash_password
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User


def _user(db, email: str, role: str, active: bool = True) -> User:
    u = User(
        email=email,
        hashed_password=hash_password("TestPass123!"),
        full_name=email,
        role=role,
        is_active=active,
    )
    db.add(u)
    db.flush()
    return u


def _restaurant(db, owner: User, slug: str, status: str) -> Restaurant:
    r = Restaurant(
        owner_id=owner.id,
        slug=slug,
        name=slug,
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
        approval_status=status,
    )
    db.add(r)
    db.flush()
    return r


def _booking(db, restaurant: Restaurant, guest: User, status: str) -> None:
    db.add(
        Reservation(
            restaurant_id=restaurant.id,
            user_id=guest.id,
            party_size=2,
            reservation_date=date(2026, 10, 1),
            reservation_start=time(20, 0),
            reservation_end=time(21, 30),
            status=status,
        )
    )


@pytest.fixture()
def admin_headers(db) -> dict:
    admin = _user(db, "admin@example.com", "platform_admin")
    db.commit()
    return {
        "Authorization": f"Bearer {create_access_token(admin.id, token_version=admin.token_version)}"
    }


def test_overview_ignores_deactivated_accounts_and_what_they_own(
    client, db, admin_headers
):
    real_owner = _user(db, "real@example.com", "restaurant_admin")
    seed_owner = _user(db, "seed@example.com", "restaurant_admin", active=False)
    real_guest = _user(db, "guest@example.com", "diner")
    seed_guest = _user(db, "seedguest@example.com", "diner", active=False)

    live = _restaurant(db, real_owner, "live", "approved")
    _restaurant(db, real_owner, "waiting", "pending")
    seeded = _restaurant(db, seed_owner, "seeded", "approved")

    _booking(db, live, real_guest, "confirmed")
    _booking(db, live, real_guest, "cancelled")
    _booking(db, seeded, seed_guest, "confirmed")
    _booking(db, seeded, seed_guest, "confirmed")
    db.commit()

    res = client.get("/admin/metrics", headers=admin_headers)

    assert res.status_code == 200, res.text
    assert res.json() == {
        "total_restaurants": 2,
        "approved_restaurants": 1,
        "pending_restaurants": 1,
        "total_users": 3,  # admin, real owner, real guest
        "total_reservations": 2,
        "confirmed_reservations": 1,
    }
