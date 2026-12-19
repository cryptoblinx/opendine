"""Diner phones are stored in E.164 and lose their verification when they change."""

from datetime import datetime, timezone

import pytest

from app.core.phone import to_e164
from app.models.user import User

VALID_USER = {
    "email": "phone@example.com",
    "password": "StrongPass1!",
    "full_name": "Phone Diner",
    "role": "diner",
}


@pytest.mark.parametrize(
    "raw",
    [
        "612 345 678",
        "612-345-678",
        "0034612345678",
        "+34 612 345 678",
        "(+34) 612.345.678",
        "34612345678",
        "34 612 345 678",
    ],
)
def test_to_e164_spanish_numbers(raw):
    assert to_e164(raw) == "+34612345678"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("+44 7911 123456", "+447911123456"),
        ("0044 7911 123456", "+447911123456"),
        ("+1 415 555 2671", "+14155552671"),
    ],
)
def test_to_e164_keeps_foreign_numbers(raw, expected):
    assert to_e164(raw) == expected


@pytest.mark.parametrize("raw", ["912345678", "812345678", "712345678"])
def test_to_e164_accepts_every_spanish_range(raw):
    assert to_e164(raw) == "+34" + raw


@pytest.mark.parametrize("raw", [None, "  "])
def test_to_e164_blank_is_none(raw):
    assert to_e164(raw) is None


@pytest.mark.parametrize(
    "raw",
    [
        "abc",
        "12",
        "+0123",
        # Spanish numbers are nine digits starting 6 to 9.
        "612345",
        "0612345678",
        "+34612345",
        "+346123456789",
        "+34512345678",
        "0034 0612345678",
        "3461234567",
    ],
)
def test_to_e164_refuses_garbage(raw):
    with pytest.raises(ValueError, match="Invalid phone number"):
        to_e164(raw)


def test_the_code_counter_has_a_database_default_like_migration_041():
    assert User.__table__.c.phone_code_sends.server_default.arg == "0"


def test_register_stores_the_phone_in_e164(client, db):
    res = client.post("/auth/register", json={**VALID_USER, "phone": "612 345 678"})
    assert res.status_code == 201, res.text
    assert res.json()["user"]["phone_verified"] is False
    user = db.query(User).filter(User.email == VALID_USER["email"]).one()
    assert user.phone == "+34612345678"


def test_register_refuses_an_invalid_phone(client):
    res = client.post("/auth/register", json={**VALID_USER, "phone": "abc"})
    assert res.status_code == 422


@pytest.mark.parametrize(
    "email", ["abc@wa.placeholder.example.com", "abc@WA.PLACEHOLDER.EXAMPLE.COM"]
)
def test_register_refuses_a_placeholder_email(client, db, email):
    res = client.post("/auth/register", json={**VALID_USER, "email": email})
    assert res.status_code == 400
    assert db.query(User).count() == 0


RESERVED = "This email cannot be used. Please use another one."
TAKEAWAY_SIGNUP = {
    "business_name": "Bar Reservado",
    "full_name": "Dueña Reservada",
    "password": "Password123!",
    "tax_id": "B12345674",
}
ADMIN_NEW_USER = {
    "email": "nuevo@example.com",
    "full_name": "Nuevo Usuario",
    "password": "Password123!",
    "role": "diner",
}


@pytest.mark.parametrize(
    ("email", "reserved"),
    [
        ("abc@wa.placeholder.example.com", True),
        (" ABC@Wa.Placeholder.Example.Com ", True),
        ("abc@example.com", False),
        ("abc@example.com", False),
        ("wa.placeholder.example.com@example.com", False),
    ],
)
def test_placeholder_emails_are_reserved(email, reserved):
    from app.core.phone import is_reserved_email

    assert is_reserved_email(email) is reserved


@pytest.mark.parametrize(
    "email", ["abc@wa.placeholder.example.com", "abc@WA.PLACEHOLDER.EXAMPLE.COM"]
)
def test_takeaway_signup_refuses_a_placeholder_email(client, db, email):
    # Anyone can compute a number's placeholder email; taking it first would
    # make the concierge fail for that number.
    res = client.post("/takeaway/signup", json={**TAKEAWAY_SIGNUP, "email": email})
    assert res.status_code == 400
    assert res.json()["detail"] == RESERVED
    assert db.query(User).count() == 0


def test_admin_user_creation_refuses_a_placeholder_email(client, db, admin_auth):
    res = client.post(
        "/admin/users",
        json={**ADMIN_NEW_USER, "email": "abc@wa.placeholder.example.com"},
        headers=admin_auth,
    )
    assert res.status_code == 400
    assert res.json()["detail"] == RESERVED
    assert (
        db.query(User).filter(User.email == "abc@wa.placeholder.example.com").first()
        is None
    )


def test_admin_user_creation_stores_the_phone_in_e164(client, db, admin_auth):
    res = client.post(
        "/admin/users",
        json={**ADMIN_NEW_USER, "phone": "612 345 678"},
        headers=admin_auth,
    )
    assert res.status_code == 200, res.text
    assert res.json()["phone"] == "+34612345678"
    user = db.query(User).filter(User.email == ADMIN_NEW_USER["email"]).one()
    assert user.phone == "+34612345678"


def test_admin_user_creation_refuses_an_invalid_phone(client, db, admin_auth):
    res = client.post(
        "/admin/users", json={**ADMIN_NEW_USER, "phone": "abc"}, headers=admin_auth
    )
    assert res.status_code == 422
    assert db.query(User).filter(User.email == ADMIN_NEW_USER["email"]).first() is None


def _register_with_phone(client, db):
    res = client.post("/auth/register", json={**VALID_USER, "phone": "612345678"})
    assert res.status_code == 201, res.text
    user = db.query(User).filter(User.email == VALID_USER["email"]).one()
    user.phone_verified_at = datetime.now(timezone.utc)
    db.commit()
    return user, {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_changing_the_phone_clears_the_verification(client, db):
    user, headers = _register_with_phone(client, db)
    res = client.patch("/auth/me", json={"phone": "699 111 222"}, headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["phone"] == "+34699111222"
    assert res.json()["phone_verified"] is False
    db.refresh(user)
    assert user.phone_verified_at is None


def test_saving_the_same_phone_keeps_the_verification(client, db):
    user, headers = _register_with_phone(client, db)
    res = client.patch("/auth/me", json={"phone": "612 345 678"}, headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["phone_verified"] is True
    db.refresh(user)
    assert user.phone_verified_at is not None


def test_any_write_path_clears_the_verification(client, db):
    user, _ = _register_with_phone(client, db)
    user.phone = "+34600000000"
    db.flush()
    assert user.phone_verified_at is None


def test_constructing_a_user_with_a_phone_does_not_touch_verification(db):
    stamp = datetime.now(timezone.utc)
    user = User(
        email="new@example.com",
        hashed_password="x",
        full_name="New",
        phone="+34600000001",
        phone_verified_at=stamp,
    )
    assert user.phone_verified_at == stamp
