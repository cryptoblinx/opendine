"""Only a proven phone is a concierge identity or receives reservation messages."""

from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.models.user import User
from app.services import sms_service, whatsapp_service
from app.services.concierge_service import find_or_create_user
from app.services.concierge_tools import WHATSAPP_PLACEHOLDER_PASSWORD
from app.services.phone_identity import WHATSAPP_PLACEHOLDER_PASSWORD as MOVED
from app.services.phone_identity import confirm_phone, verified_owner

PHONE = "+34612345678"


def _account(db, *, verified: bool, phone: str = PHONE, placeholder: bool = False):
    user = User(
        email=f"{'ghost' if placeholder else 'real'}-{phone}@example.com",
        hashed_password=WHATSAPP_PLACEHOLDER_PASSWORD if placeholder else "hash",
        full_name="Test Diner",
        phone=phone,
        role="diner",
    )
    db.add(user)
    db.flush()
    if verified:
        user.phone_verified_at = datetime.now(timezone.utc)
        db.flush()
    return user


def _reservation():
    return SimpleNamespace(
        party_size=2,
        reservation_date=date(2026, 12, 1),
        reservation_start=time(21, 0),
    )


def test_the_placeholder_constant_is_shared():
    assert MOVED == WHATSAPP_PLACEHOLDER_PASSWORD == "!whatsapp_ghost"


def test_a_verified_account_is_the_concierge_identity(db):
    user = _account(db, verified=True)
    before = db.query(User).count()

    assert find_or_create_user(db, PHONE).id == user.id
    assert db.query(User).count() == before


def test_an_unverified_account_is_still_ignored(db):
    user = _account(db, verified=False)

    found = find_or_create_user(db, PHONE)

    assert found.id != user.id
    assert found.hashed_password == WHATSAPP_PLACEHOLDER_PASSWORD


def test_a_verified_owner_wins_over_an_existing_placeholder(db):
    ghost = find_or_create_user(db, PHONE)
    user = _account(db, verified=True)

    found = find_or_create_user(db, PHONE)

    assert found.id == user.id
    assert found.id != ghost.id


def test_after_a_phone_change_the_concierge_stops_matching(db):
    user = _account(db, verified=True)
    user.phone = "+34600000000"
    db.flush()

    found = find_or_create_user(db, PHONE)

    assert found.id != user.id
    assert found.hashed_password == WHATSAPP_PLACEHOLDER_PASSWORD


def _gate_cases(module, prefix):
    return [
        getattr(module, f"{prefix}_{name}")
        for name in ("confirmed", "cancelled", "reminder")
    ]


@pytest.mark.parametrize(
    "sender", _gate_cases(whatsapp_service, "whatsapp_reservation")
)
def test_reservation_whatsapp_goes_only_to_a_proven_phone(db, monkeypatch, sender):
    sent = []
    monkeypatch.setattr(
        whatsapp_service, "_send", lambda to, body, **_kwargs: sent.append(to)
    )

    sender(_account(db, verified=False, phone="+34611000001"), _reservation(), None)
    assert sent == []

    sender(_account(db, verified=True, phone="+34611000002"), _reservation(), None)
    assert sent == ["+34611000002"]

    sender(
        _account(db, verified=False, phone="+34611000003", placeholder=True),
        _reservation(),
        None,
    )
    assert sent == ["+34611000002", "+34611000003"]


@pytest.mark.parametrize("sender", _gate_cases(sms_service, "sms_reservation"))
def test_sms_goes_only_to_a_proven_phone(db, monkeypatch, sender):
    sent = []
    monkeypatch.setattr(sms_service, "_send", lambda to, body: sent.append(to))

    sender(_account(db, verified=False, phone="+34611000001"), _reservation(), None)
    assert sent == []

    sender(_account(db, verified=True, phone="+34611000002"), _reservation(), None)
    assert sent == ["+34611000002"]

    sender(
        _account(db, verified=False, phone="+34611000003", placeholder=True),
        _reservation(),
        None,
    )
    assert sent == ["+34611000002", "+34611000003"]


def _verified_at(db, email, moment, phone=PHONE):
    user = User(
        email=email,
        hashed_password="hash",
        full_name="Test Diner",
        phone=phone,
        role="diner",
        phone_verified_at=moment,
    )
    db.add(user)
    db.flush()
    return user


def test_of_two_verified_accounts_the_later_owns_the_number(db):
    now = datetime.now(timezone.utc)
    later = _verified_at(db, "later@example.com", now)
    _verified_at(db, "earlier@example.com", now - timedelta(hours=1))

    assert verified_owner(db, PHONE).id == later.id
    assert find_or_create_user(db, PHONE).id == later.id


def test_confirm_phone_uses_the_number_it_was_given(db):
    """The checked number, not whatever the account object holds, decides
    whose verification is cleared."""
    victim = _verified_at(
        db, "victim@example.com", datetime.now(timezone.utc), phone="+34699999999"
    )
    account = _account(db, verified=False)

    confirm_phone(db, account, PHONE)

    db.refresh(victim)
    assert victim.phone_verified_at is not None
    assert verified_owner(db, PHONE).id == account.id
    assert verified_owner(db, "+34699999999").id == victim.id
