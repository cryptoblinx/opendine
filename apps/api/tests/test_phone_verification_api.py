"""Diners prove their phone with a Twilio Verify code.

Twilio is never reached: the module's three entry points are patched.
"""

from datetime import date, datetime, time, timedelta, timezone
from types import SimpleNamespace

import pytest
import requests
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.guest_profile import GuestProfile
from app.models.notification import Notification
from app.models.reservation import Reservation
from app.models.review import Review
from app.models.user import User
from app.models.waitlist import WaitlistEntry
from app.models.whatsapp import WhatsAppConversation
from app.services import twilio_verify
from app.services.concierge_service import find_or_create_user
from app.services.phone_identity import WHATSAPP_PLACEHOLDER_PASSWORD, verified_owner
from tests.conftest import DINER_DATA

PHONE = "+34612345678"
VICTIM = "+34699999999"
UK = "+447911123456"
NOT_AVAILABLE = "SMS verification is not available right now."
PHONE_CHANGED = "Your phone number has changed. Request a new code."
CLIENTS_ONLY = "Only for diner accounts."
SPAIN_ONLY = "For now we only verify phone numbers from supported countries."


@pytest.fixture()
def twilio(monkeypatch):
    """Verify configured; records every send; the code check answers `valid`."""

    class Fake:
        sends: list
        valid = True
        send_error: Exception | None = None
        check_error: Exception | None = None

    fake = Fake()
    fake.sends = []

    def send_code(phone, lang):
        if fake.send_error:
            raise fake.send_error
        fake.sends.append((phone, lang))

    def code_is_valid(phone, code):
        if fake.check_error:
            raise fake.check_error
        return fake.valid

    monkeypatch.setattr(twilio_verify, "is_configured", lambda: True)
    monkeypatch.setattr(twilio_verify, "send_code", send_code)
    monkeypatch.setattr(twilio_verify, "code_is_valid", code_is_valid)
    return fake


_REAL_SEND_CODE = twilio_verify.send_code


def _set_phone(client, headers, phone=PHONE):
    res = client.patch("/auth/me", json={"phone": phone}, headers=headers)
    assert res.status_code == 200, res.text


def _user(db, email):
    return db.query(User).filter(User.email == email).one()


def _second_diner(client, email="other@example.com"):
    res = client.post("/auth/register", json={**DINER_DATA, "email": email})
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture()
def savepoint_requests(db):
    """Serve requests from a savepoint-joined session on the test connection.

    The shared test session wraps everything in one connection transaction, so a
    request's `db.rollback()` would also discard the fixtures. A savepoint
    confines it to the request's own work, as in production where the account
    is already committed.
    """
    # pysqlite opens the test transaction lazily, at its first write. A
    # SAVEPOINT before that starts a real transaction that its RELEASE commits,
    # leaking rows into later tests; a no-op write opens the test one first.
    db.connection().exec_driver_sql("DELETE FROM users WHERE 1 = 0")

    def savepoint_session():
        with Session(
            bind=db.get_bind(), join_transaction_mode="create_savepoint"
        ) as session:
            yield session

    app.dependency_overrides[get_db] = savepoint_session


def test_send_code_sends_to_the_diners_phone(client, diner_headers, twilio):
    _set_phone(client, diner_headers)

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 204, res.text
    assert twilio.sends == [(PHONE, "en")]


def test_send_code_with_a_new_phone_saves_it_and_clears_the_verification(
    client, db, diner_headers, twilio
):
    _set_phone(client, diner_headers)
    user = _user(db, DINER_DATA["email"])
    user.phone_verified_at = datetime.now(timezone.utc)
    db.commit()

    res = client.post(
        "/auth/phone/send-code", json={"phone": "699 111 222"}, headers=diner_headers
    )

    assert res.status_code == 204, res.text
    db.refresh(user)
    assert user.phone == "+34699111222"
    assert user.phone_verified_at is None
    assert twilio.sends == [("+34699111222", "en")]


def test_send_code_normalises_a_legacy_stored_phone(client, db, diner_headers, twilio):
    user = _user(db, DINER_DATA["email"])
    user.phone = "612 345 678"  # stored before phones were normalised
    db.commit()

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 204, res.text
    assert twilio.sends == [(PHONE, "en")]
    db.refresh(user)
    assert user.phone == PHONE


def test_send_code_with_an_unusable_stored_phone_is_422(
    client, db, diner_headers, twilio
):
    user = _user(db, DINER_DATA["email"])
    user.phone = "not a phone"
    db.commit()

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 422
    assert res.json()["detail"] == "Invalid phone number"
    assert twilio.sends == []


def test_send_code_without_a_phone_is_refused(client, diner_headers, twilio):
    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 400
    assert res.json()["detail"] == "Add your phone number first"
    assert twilio.sends == []


def test_the_phone_endpoints_require_a_session(client, twilio):
    assert client.post("/auth/phone/send-code", json={}).status_code == 401
    assert client.post("/auth/phone/verify", json={"code": "123456"}).status_code == 401


def test_send_code_when_verify_is_not_configured_answers_503(
    client, db, diner_headers, twilio, monkeypatch
):
    _set_phone(client, diner_headers)
    monkeypatch.setattr(twilio_verify, "is_configured", lambda: False)

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 503
    assert res.json()["detail"] == NOT_AVAILABLE
    assert twilio.sends == []
    # A refusal that never reached Twilio does not use up the diner's daily sends.
    assert _user(db, DINER_DATA["email"]).phone_code_sends == 0


def test_verify_when_verify_is_not_configured_answers_503(
    client, diner_headers, twilio, monkeypatch
):
    _set_phone(client, diner_headers)
    monkeypatch.setattr(twilio_verify, "is_configured", lambda: False)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 503
    assert res.json()["detail"] == NOT_AVAILABLE


def test_the_sixth_send_in_a_day_is_refused(client, db, diner_headers, twilio):
    _set_phone(client, diner_headers)

    for _ in range(5):
        res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)
        assert res.status_code == 204
    sixth = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert sixth.status_code == 429
    assert len(twilio.sends) == 5

    user = _user(db, DINER_DATA["email"])
    user.phone_code_window_started_at = datetime.now(timezone.utc) - timedelta(hours=25)
    db.commit()

    again = client.post("/auth/phone/send-code", json={}, headers=diner_headers)
    assert again.status_code == 204
    assert len(twilio.sends) == 6


def test_a_twilio_failure_does_not_use_up_a_send(client, db, diner_headers, twilio):
    _set_phone(client, diner_headers)
    twilio.send_error = twilio_verify.VerifyUnavailable()

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 503
    assert _user(db, DINER_DATA["email"]).phone_code_sends == 0


def test_a_twilio_rate_limit_answers_429(client, diner_headers, twilio):
    _set_phone(client, diner_headers)
    twilio.send_error = twilio_verify.VerifyRateLimited()

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 429
    assert res.json()["detail"] == "Too many attempts. Please try again later."


def test_an_invalid_number_answers_422(client, diner_headers, twilio):
    _set_phone(client, diner_headers)
    twilio.send_error = twilio_verify.InvalidPhone()

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 422
    assert res.json()["detail"] == "Invalid phone number"


def test_a_new_phone_that_is_not_a_number_is_422(client, diner_headers, twilio):
    res = client.post(
        "/auth/phone/send-code", json={"phone": "abc"}, headers=diner_headers
    )

    assert res.status_code == 422
    assert twilio.sends == []


def test_a_right_code_verifies_the_phone(client, db, diner_headers, twilio):
    _set_phone(client, diner_headers)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 200, res.text
    assert res.json()["phone_verified"] is True
    assert res.json()["phone"] == PHONE
    assert _user(db, DINER_DATA["email"]).phone_verified_at is not None


def _phone_changes_during_the_check(monkeypatch, db, user_id, new_phone):
    """Twilio approves, while a concurrent request commits another number.

    The update goes straight to the row, past the session's identity map, as a
    PATCH /auth/me served by another worker would.
    """

    def code_is_valid(phone, code):
        db.execute(
            update(User)
            .where(User.id == user_id)
            .values(phone=new_phone)
            .execution_options(synchronize_session=False)
        )
        return True

    monkeypatch.setattr(twilio_verify, "code_is_valid", code_is_valid)


def test_a_phone_changed_during_the_code_check_is_not_verified(
    client, db, diner_headers, twilio, monkeypatch
):
    _set_phone(client, diner_headers)
    user_id = _user(db, DINER_DATA["email"]).id
    _phone_changes_during_the_check(monkeypatch, db, user_id, VICTIM)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 409
    assert res.json()["detail"] == PHONE_CHANGED
    db.expire_all()
    user = db.get(User, user_id)
    assert user.phone == VICTIM
    assert user.phone_verified_at is None
    assert verified_owner(db, VICTIM) is None


def test_a_phone_changed_during_the_code_check_leaves_its_owner_alone(
    client, db, diner_headers, twilio, monkeypatch
):
    victim_headers = _second_diner(client, "victim@example.com")
    _set_phone(client, victim_headers, VICTIM)
    victim = _user(db, "victim@example.com")
    victim.phone_verified_at = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    _set_phone(client, diner_headers)
    attacker_id = _user(db, DINER_DATA["email"]).id
    _phone_changes_during_the_check(monkeypatch, db, attacker_id, VICTIM)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 409
    db.expire_all()
    assert db.get(User, attacker_id).phone_verified_at is None
    assert db.get(User, victim.id).phone_verified_at is not None
    assert verified_owner(db, VICTIM).id == victim.id
    assert find_or_create_user(db, VICTIM).id == victim.id


def test_a_stale_phone_change_after_verify_still_clears_the_verification(
    client, db, diner_headers, twilio
):
    _set_phone(client, diner_headers)
    user_id = _user(db, DINER_DATA["email"]).id
    # A second session on the test connection: its own identity map, the same
    # rows. Its commit flushes into the test transaction without ending it.
    with Session(
        bind=db.get_bind(), join_transaction_mode="rollback_only"
    ) as patch_session:
        # PATCH /auth/me loads the account while it is still unverified...
        stale = patch_session.get(User, user_id)
        assert stale.phone_verified_at is None
        # ...verify commits meanwhile...
        res = client.post(
            "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
        )
        assert res.status_code == 200, res.text
        # ...and then PATCH writes its new number.
        stale.phone = VICTIM
        patch_session.commit()

    db.expire_all()
    user = db.get(User, user_id)
    assert user.phone == VICTIM
    assert user.phone_verified_at is None
    assert verified_owner(db, VICTIM) is None


def test_verify_checks_the_stored_phone_with_twilio(
    client, diner_headers, twilio, monkeypatch
):
    _set_phone(client, diner_headers)
    checked = []

    def code_is_valid(phone, code):
        checked.append((phone, code))
        return True

    monkeypatch.setattr(twilio_verify, "code_is_valid", code_is_valid)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 200, res.text
    assert checked == [(PHONE, "123456")]


def test_a_wrong_or_expired_code_is_refused(client, db, diner_headers, twilio):
    _set_phone(client, diner_headers)
    twilio.valid = False

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 400
    assert res.json()["detail"] == "Incorrect or expired code"
    assert _user(db, DINER_DATA["email"]).phone_verified_at is None


def test_a_code_that_is_not_digits_is_422(client, diner_headers, twilio):
    _set_phone(client, diner_headers)

    res = client.post(
        "/auth/phone/verify", json={"code": "12ab"}, headers=diner_headers
    )

    assert res.status_code == 422


def test_verify_without_a_phone_is_refused(client, diner_headers, twilio):
    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 400
    assert res.json()["detail"] == "Add your phone number first"


def test_verifying_a_number_takes_it_from_another_account(
    client, db, diner_headers, twilio
):
    _set_phone(client, diner_headers)
    client.post("/auth/phone/verify", json={"code": "123456"}, headers=diner_headers)
    first = _user(db, DINER_DATA["email"])
    assert first.phone_verified_at is not None

    other_headers = _second_diner(client)
    _set_phone(client, other_headers)
    res = client.post(
        "/auth/phone/verify", json={"code": "654321"}, headers=other_headers
    )

    assert res.status_code == 200, res.text
    db.refresh(first)
    second = _user(db, "other@example.com")
    assert first.phone_verified_at is None
    assert second.phone_verified_at is not None
    assert find_or_create_user(db, PHONE).id == second.id


def _placeholder(db):
    ghost = User(
        email="wa-612345678@wa.placeholder.example.com",
        hashed_password=WHATSAPP_PLACEHOLDER_PASSWORD,
        full_name="WhatsApp Diner",
        phone=PHONE,
        role="diner",
    )
    db.add(ghost)
    db.flush()
    return ghost


def _reservation(db, restaurant_id, user_id):
    row = Reservation(
        restaurant_id=restaurant_id,
        user_id=user_id,
        party_size=2,
        reservation_date=date(2026, 12, 1),
        reservation_start=time(21, 0),
        reservation_end=time(22, 30),
        status="confirmed",
        source="whatsapp",
    )
    db.add(row)
    db.flush()
    return row


def test_verifying_moves_the_placeholder_history(
    client, db, diner_headers, restaurant, twilio
):
    ghost = _placeholder(db)
    reservation = _reservation(db, restaurant["id"], ghost.id)
    conversation = WhatsAppConversation(
        restaurant_id=restaurant["id"], customer_phone=PHONE, user_id=ghost.id
    )
    waitlist = WaitlistEntry(
        restaurant_id=restaurant["id"],
        user_id=ghost.id,
        requested_date=date(2026, 12, 2),
        requested_time="21:00",
        party_size=2,
    )
    review = Review(
        restaurant_id=restaurant["id"],
        user_id=ghost.id,
        reservation_id=reservation.id,
        rating=5,
    )
    notification = Notification(
        user_id=ghost.id, type="reservation", title="Reserva", body="Confirmada"
    )
    db.add_all([conversation, waitlist, review, notification])
    db.commit()
    _set_phone(client, diner_headers)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 200, res.text
    account = _user(db, DINER_DATA["email"])
    for row in (reservation, conversation, waitlist, review, notification):
        db.refresh(row)
        assert row.user_id == account.id
    assert db.get(User, ghost.id) is not None


def test_a_guest_profile_is_moved_only_when_the_account_has_none(
    client, db, diner_headers, restaurant, owner_headers, twilio
):
    second = client.post(
        "/restaurants",
        json={
            "name": "Second Place",
            "cuisine_type": "tapas",
            "price_range": 2,
            "address": "Test Street 2",
            "city": "Valencia",
            "postal_code": "46002",
            "tax_id": "B12345674",
        },
        headers=owner_headers,
    ).json()
    account = _user(db, DINER_DATA["email"])
    ghost = _placeholder(db)
    own = GuestProfile(
        restaurant_id=restaurant["id"], user_id=account.id, internal_notes="mine"
    )
    ghost_first = GuestProfile(
        restaurant_id=restaurant["id"], user_id=ghost.id, internal_notes="ghost"
    )
    ghost_second = GuestProfile(restaurant_id=second["id"], user_id=ghost.id)
    db.add_all([own, ghost_first, ghost_second])
    db.commit()
    _set_phone(client, diner_headers)

    res = client.post(
        "/auth/phone/verify", json={"code": "123456"}, headers=diner_headers
    )

    assert res.status_code == 200, res.text
    db.refresh(own)
    db.refresh(ghost_first)
    db.refresh(ghost_second)
    assert own.user_id == account.id and own.internal_notes == "mine"
    assert ghost_first.user_id == ghost.id
    assert ghost_second.user_id == account.id


def test_register_with_a_phone_sends_a_code(client, twilio):
    res = client.post("/auth/register", json={**DINER_DATA, "phone": "612 345 678"})

    assert res.status_code == 201, res.text
    assert twilio.sends == [(PHONE, "en")]
    assert res.json()["phone_code_sent"] is True


def test_register_survives_twilio_failing(client, db, twilio, savepoint_requests):
    twilio.send_error = twilio_verify.VerifyUnavailable()

    res = client.post("/auth/register", json={**DINER_DATA, "phone": PHONE})

    assert res.status_code == 201, res.text
    assert res.json()["phone_code_sent"] is False
    user = _user(db, DINER_DATA["email"])
    assert user.phone == PHONE
    # The failed send leaves no half-opened send window behind.
    assert user.phone_code_sends == 0
    assert user.phone_code_window_started_at is None


def test_register_without_verify_configured_sends_nothing(client, twilio, monkeypatch):
    monkeypatch.setattr(twilio_verify, "is_configured", lambda: False)

    res = client.post("/auth/register", json={**DINER_DATA, "phone": PHONE})

    assert res.status_code == 201, res.text
    assert twilio.sends == []
    assert res.json()["phone_code_sent"] is False


def test_register_without_a_phone_sends_nothing(client, twilio):
    res = client.post("/auth/register", json=DINER_DATA)

    assert res.status_code == 201, res.text
    assert twilio.sends == []
    assert res.json()["phone_code_sent"] is False


def test_an_owner_signup_with_a_phone_sends_nothing(client, twilio):
    # Only diners can verify a phone, so no one else is texted a code.
    res = client.post(
        "/auth/register",
        json={**DINER_DATA, "role": "restaurant_admin", "phone": PHONE},
    )

    assert res.status_code == 201, res.text
    assert twilio.sends == []
    assert res.json()["phone_code_sent"] is False


def test_login_answers_as_before(client, twilio):
    client.post("/auth/register", json={**DINER_DATA, "phone": PHONE})

    res = client.post(
        "/auth/login",
        json={"email": DINER_DATA["email"], "password": DINER_DATA["password"]},
    )

    assert res.status_code == 200, res.text
    assert set(res.json()) == {"access_token", "token_type", "user"}


# --- Verify only texts the countries the product serves -----------------------------


def test_the_verify_countries_default_to_spain():
    assert settings.model_fields["PHONE_VERIFY_COUNTRY_PREFIXES"].default == "+34"


def test_send_code_to_a_number_outside_spain_is_refused_but_kept(
    client, db, diner_headers, twilio
):
    res = client.post(
        "/auth/phone/send-code",
        json={"phone": "+44 7911 123456"},
        headers=diner_headers,
    )

    assert res.status_code == 422
    assert res.json()["detail"] == SPAIN_ONLY
    assert twilio.sends == []
    user = _user(db, DINER_DATA["email"])
    db.refresh(user)
    assert user.phone == UK
    assert user.phone_code_sends == 0


def test_send_code_to_a_stored_number_outside_spain_is_refused(
    client, diner_headers, twilio
):
    _set_phone(client, diner_headers, UK)

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 422
    assert res.json()["detail"] == SPAIN_ONLY
    assert twilio.sends == []


def test_register_with_a_number_outside_spain_sends_nothing(client, db, twilio):
    res = client.post("/auth/register", json={**DINER_DATA, "phone": "+44 7911 123456"})

    assert res.status_code == 201, res.text
    assert res.json()["phone_code_sent"] is False
    assert twilio.sends == []
    assert _user(db, DINER_DATA["email"]).phone == UK


def test_the_verify_countries_come_from_the_setting(
    client, diner_headers, twilio, monkeypatch
):
    monkeypatch.setattr(settings, "PHONE_VERIFY_COUNTRY_PREFIXES", "+34, +44")
    _set_phone(client, diner_headers, UK)

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 204, res.text
    assert twilio.sends == [(UK, "en")]


def test_the_verify_service_sid_defaults_to_empty():
    assert settings.model_fields["TWILIO_VERIFY_SERVICE_SID"].default == ""


# --- the Twilio wrapper, against a fake client -------------------------------


class _Calls:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class _FakeService:
    def __init__(self, outcome):
        self.verifications = _Calls(outcome)
        self.verification_checks = _Calls(outcome)


class _FakeClient:
    def __init__(self, outcome):
        self.service = _FakeService(outcome)
        self.sid = None
        self.verify = SimpleNamespace(v2=SimpleNamespace(services=self._services))

    def _services(self, sid):
        self.sid = sid
        return self.service


def _wire(monkeypatch, outcome):
    client = _FakeClient(outcome)
    monkeypatch.setattr(twilio_verify, "_client", lambda: client)
    monkeypatch.setattr(settings, "TWILIO_VERIFY_SERVICE_SID", "VA123")
    return client


def _rest(code, status=400):
    from twilio.base.exceptions import TwilioRestException

    return TwilioRestException(status, "/uri", "boom", code)


def test_send_code_asks_twilio_for_an_sms_in_the_diners_language(monkeypatch):
    client = _wire(monkeypatch, object())

    twilio_verify.send_code(PHONE, "en")

    assert client.sid == "VA123"
    assert client.service.verifications.calls == [
        {"to": PHONE, "channel": "sms", "locale": "en"}
    ]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (_rest(60203, 429), twilio_verify.VerifyRateLimited),
        (_rest(60202, 429), twilio_verify.VerifyRateLimited),
        (_rest(20429, 429), twilio_verify.VerifyRateLimited),
        (_rest(60200), twilio_verify.InvalidPhone),
        (_rest(21211), twilio_verify.InvalidPhone),
        (_rest(60205), twilio_verify.InvalidPhone),
        (_rest(20003, 401), twilio_verify.VerifyUnavailable),
        (_rest(None, 503), twilio_verify.VerifyUnavailable),
        (ConnectionError("down"), twilio_verify.VerifyUnavailable),
        (requests.exceptions.Timeout("slow"), twilio_verify.VerifyUnavailable),
    ],
)
def test_twilio_errors_become_verify_errors(monkeypatch, error, expected):
    _wire(monkeypatch, error)

    with pytest.raises(expected):
        twilio_verify.send_code(PHONE, "es")
    with pytest.raises(expected):
        twilio_verify.code_is_valid(PHONE, "123456")


def test_a_missing_service_sid_is_unavailable(monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_VERIFY_SERVICE_SID", "")

    with pytest.raises(twilio_verify.VerifyUnavailable):
        twilio_verify.send_code(PHONE, "es")


def test_code_is_valid_only_when_twilio_approves(monkeypatch):
    _wire(monkeypatch, SimpleNamespace(status="approved"))
    assert twilio_verify.code_is_valid(PHONE, "123456") is True
    _wire(monkeypatch, SimpleNamespace(status="pending"))
    assert twilio_verify.code_is_valid(PHONE, "123456") is False


def test_no_pending_verification_is_a_wrong_code(monkeypatch):
    _wire(monkeypatch, _rest(20404, 404))

    assert twilio_verify.code_is_valid(PHONE, "123456") is False


def test_the_twilio_client_is_built_with_a_ten_second_timeout(monkeypatch):
    built = {}

    class RecordingClient:
        def __init__(self, *args, **kwargs):
            built.update(kwargs)

    import twilio.rest

    monkeypatch.setattr(twilio.rest, "Client", RecordingClient)

    twilio_verify._client()

    assert built["http_client"].timeout == 10


def test_register_survives_twilio_timing_out(client, db, twilio, savepoint_requests):
    twilio.send_error = requests.exceptions.Timeout("slow")

    res = client.post("/auth/register", json={**DINER_DATA, "phone": PHONE})

    assert res.status_code == 201, res.text
    assert res.json()["phone_code_sent"] is False
    assert _user(db, DINER_DATA["email"]) is not None


def test_a_timeout_on_send_code_answers_503(client, diner_headers, twilio, monkeypatch):
    _set_phone(client, diner_headers)
    _wire(monkeypatch, requests.exceptions.Timeout("slow"))
    monkeypatch.setattr(twilio_verify, "send_code", _REAL_SEND_CODE)
    monkeypatch.setattr(twilio_verify, "is_configured", lambda: True)

    res = client.post("/auth/phone/send-code", json={}, headers=diner_headers)

    assert res.status_code == 503


_PHONE_ENDPOINT_CALLS = [
    ("/auth/phone/send-code", {}),
    ("/auth/phone/send-code", {"phone": "699 111 222"}),
    ("/auth/phone/verify", {"code": "123456"}),
]


def test_an_owner_cannot_use_the_phone_endpoints(client, db, owner_headers, twilio):
    client.patch("/auth/me", json={"phone": PHONE}, headers=owner_headers)

    for path, body in _PHONE_ENDPOINT_CALLS:
        res = client.post(path, json=body, headers=owner_headers)
        assert res.status_code == 403, (path, body)
        assert res.json()["detail"] == CLIENTS_ONLY

    assert twilio.sends == []
    owner = _user(db, "owner@example.com")
    db.refresh(owner)
    assert owner.phone == PHONE
    assert owner.phone_verified_at is None
