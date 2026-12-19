"""Outbound WhatsApp leaves from the restaurant's own number.

Inbound already picks the restaurant from the `To` field via `whatsapp_numbers`.
Outbound used to ignore that and always send from `TWILIO_WHATSAPP_FROM`, so a
diner who wrote to restaurant B was answered from restaurant A's number.
"""

import logging
from datetime import date, datetime, time, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.core.config import settings
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.models.whatsapp import WhatsAppConversation, WhatsAppMessage, WhatsAppNumber
from app.routers import webhooks_whatsapp
from app.services import concierge_service, no_ai_reply, notification_service
from app.services.voice_summary import send_call_summary
from app.models.voice_call import VoiceCall

DINER = "+34600111222"
GLOBAL_FROM = "whatsapp:+34000000000"


def _restaurant(db, slug: str) -> Restaurant:
    restaurant = Restaurant(
        slug=slug,
        name=slug,
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    restaurant.owner_id = f"owner-{slug}"
    db.add(restaurant)
    db.flush()
    return restaurant


def _number(db, restaurant: Restaurant, phone: str, *, active: bool = True) -> None:
    db.add(
        WhatsAppNumber(
            restaurant_id=restaurant.id,
            phone_number=phone,
            is_active=active,
        )
    )
    db.flush()


def _capable(monkeypatch) -> None:
    monkeypatch.setattr(settings, "WHATSAPP_ENABLED", True, raising=False)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "AC-test", raising=False)
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "token", raising=False)
    monkeypatch.setattr(settings, "TWILIO_WHATSAPP_FROM", GLOBAL_FROM, raising=False)


def _twilio() -> MagicMock:
    client = MagicMock()
    client.messages.create.return_value = MagicMock(sid="SM-new", status="queued")
    return client


def _from(client: MagicMock) -> str:
    return client.messages.create.call_args.kwargs["from_"]


def _reply(db, restaurant: Restaurant, twilio: MagicMock) -> None:
    with (
        patch.object(concierge_service, "generate_reply", return_value="Hay mesa."),
        patch("twilio.rest.Client", return_value=twilio),
    ):
        concierge_service.process_inbound_message(db, restaurant, DINER, "Hola")


class TestEachRestaurantRepliesFromItsOwnNumber:
    def test_two_restaurants_reply_from_their_own_numbers(self, db, monkeypatch):
        bar_a = _restaurant(db, "bar-a")
        bar_b = _restaurant(db, "bar-b")
        _number(db, bar_a, "+34610000001")
        _number(db, bar_b, "+34610000002")
        db.commit()
        _capable(monkeypatch)
        twilio = _twilio()

        _reply(db, bar_a, twilio)
        _reply(db, bar_b, twilio)

        froms = [call.kwargs["from_"] for call in twilio.messages.create.call_args_list]
        assert froms == ["whatsapp:+34610000001", "whatsapp:+34610000002"]
        assert all(
            call.kwargs["to"] == f"whatsapp:{DINER}"
            for call in twilio.messages.create.call_args_list
        )

    def test_the_rate_limit_reply_uses_the_restaurant_number(self, db, monkeypatch):
        bar = _restaurant(db, "bar-limit")
        _number(db, bar, "+34610000003")
        conversation = WhatsAppConversation(restaurant_id=bar.id, customer_phone=DINER)
        db.add(conversation)
        db.flush()
        now = datetime.now(timezone.utc)
        for _ in range(20):
            db.add(
                WhatsAppMessage(
                    conversation_id=conversation.id,
                    role="customer",
                    content="hola",
                    created_at=now,
                )
            )
        db.commit()
        _capable(monkeypatch)
        twilio = _twilio()

        with patch("twilio.rest.Client", return_value=twilio):
            concierge_service.process_inbound_message(db, bar, DINER, "otra vez")

        assert _from(twilio) == "whatsapp:+34610000003"
        assert "too many" in twilio.messages.create.call_args.kwargs["body"]


class TestMissingNumberFallsBack:
    def test_a_restaurant_without_a_number_uses_the_global_sender(
        self, db, monkeypatch, caplog
    ):
        bar = _restaurant(db, "bar-sin-numero")
        db.commit()
        _capable(monkeypatch)
        twilio = _twilio()

        with caplog.at_level(logging.WARNING):
            _reply(db, bar, twilio)

        assert _from(twilio) == GLOBAL_FROM
        assert bar.id in caplog.text
        assert "TWILIO_WHATSAPP_FROM" in caplog.text

    def test_an_inactive_number_is_not_a_sender(self, db, monkeypatch, caplog):
        bar = _restaurant(db, "bar-inactivo")
        _number(db, bar, "+34610000009", active=False)
        db.commit()
        _capable(monkeypatch)
        twilio = _twilio()

        with caplog.at_level(logging.WARNING):
            _reply(db, bar, twilio)

        assert _from(twilio) == GLOBAL_FROM
        assert bar.id in caplog.text
        assert "whatsapp:+34610000009" not in caplog.text


def _diner(db, phone: str) -> User:
    user = User(
        email=f"{phone}@example.com",
        hashed_password="x",
        full_name="Diner",
        phone=phone,
        role="diner",
    )
    user.phone_verified_at = datetime.now(timezone.utc)
    db.add(user)
    db.flush()
    return user


def _reservation(db, restaurant: Restaurant, user: User) -> Reservation:
    reservation = Reservation(
        restaurant_id=restaurant.id,
        user_id=user.id,
        party_size=2,
        reservation_date=date(2026, 12, 1),
        reservation_start=time(21, 0),
        reservation_end=time(23, 0),
        status="confirmed",
    )
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


@pytest.mark.parametrize(
    "notify",
    [
        "send_reservation_confirmation",
        "send_cancellation_notice",
        # Not send_reservation_reminder: reminders never go by WhatsApp
        # (test_reservation_reminders.py).
    ],
)
def test_reservation_notices_leave_from_the_restaurant(db, monkeypatch, notify):
    bar = _restaurant(db, f"bar-{notify}")
    _number(db, bar, "+34610000004")
    reservation = _reservation(db, bar, _diner(db, "+34600999001"))
    _capable(monkeypatch)
    twilio = _twilio()

    with patch("twilio.rest.Client", return_value=twilio):
        getattr(notification_service, notify)(db, reservation)

    assert _from(twilio) == "whatsapp:+34610000004"


def test_the_unavailable_notice_uses_the_restaurant_number(db, monkeypatch):
    bar = _restaurant(db, "bar-caido")
    bar.phone = "+34961000000"
    _number(db, bar, "+34610000005")
    db.commit()
    _capable(monkeypatch)
    monkeypatch.setattr(webhooks_whatsapp, "SessionLocal", lambda: db)
    monkeypatch.setattr(db, "close", lambda: None, raising=False)

    def boom(**kwargs):
        raise RuntimeError("credit balance is too low")

    monkeypatch.setattr("app.services.concierge_service.process_inbound_message", boom)
    twilio = _twilio()

    with patch("twilio.rest.Client", return_value=twilio):
        webhooks_whatsapp._process_message_background(
            restaurant_id=bar.id,
            customer_phone=DINER,
            message_body="hola",
            twilio_sid="SM-down",
        )

    assert _from(twilio) == "whatsapp:+34610000005"
    assert "+34961000000" in twilio.messages.create.call_args.kwargs["body"]


def test_the_no_ai_reply_uses_the_number_the_diner_texted(client, db, monkeypatch):
    bar = _restaurant(db, "bar-noai-from")
    bar.is_active = True
    bar.whatsapp_enabled = True
    _number(db, bar, "+34610000006")
    db.commit()
    _capable(monkeypatch)
    twilio = _twilio()

    with (
        patch("app.routers.webhooks_whatsapp.SessionLocal", return_value=db),
        patch(
            "app.routers.webhooks_whatsapp._validate_twilio_signature",
            return_value=True,
        ),
        patch.object(settings, "CONCIERGE_ENABLED", True),
        patch.object(settings, "PUBLIC_URL", "https://app.example.com"),
        patch("twilio.rest.Client", return_value=twilio),
    ):
        response = client.post(
            "/webhooks/whatsapp",
            data={
                "From": f"whatsapp:{DINER}",
                "To": "whatsapp:+34610000006",
                "Body": "¿Tenéis mesa?",
                "MessageSid": "SM-noai-from",
            },
        )

    assert response.status_code == 200
    assert _from(twilio) == "whatsapp:+34610000006"


def test_a_call_summary_leaves_from_the_restaurant_number(db, monkeypatch):
    bar = _restaurant(db, "bar-voz")
    _number(db, bar, "+34610000007")
    conversation = WhatsAppConversation(restaurant_id=bar.id, customer_phone=DINER)
    db.add(conversation)
    db.flush()
    call = VoiceCall(
        restaurant_id=bar.id,
        conversation_id=conversation.id,
        call_sid="CA-from",
        started_at=datetime.now(timezone.utc),
        outcome="message",
    )
    db.add(call)
    db.commit()
    _capable(monkeypatch)
    twilio = _twilio()

    with patch("twilio.rest.Client", return_value=twilio):
        send_call_summary(db, call, DINER)

    assert _from(twilio) == "whatsapp:+34610000007"


def test_no_ai_send_without_a_session_still_uses_the_passed_number(db, monkeypatch):
    """The webhook closes its session before the background reply runs."""
    bar = _restaurant(db, "bar-noai-direct")
    db.commit()
    _capable(monkeypatch)
    twilio = _twilio()

    with patch("twilio.rest.Client", return_value=twilio):
        no_ai_reply.send(
            DINER,
            SimpleNamespace(id=bar.id, slug=bar.slug, phone=None),
            sender="+34610000006",
        )

    assert _from(twilio) == "whatsapp:+34610000006"
