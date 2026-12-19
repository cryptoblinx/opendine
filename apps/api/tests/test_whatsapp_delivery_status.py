"""The AI disclosure has to REACH the guest, not merely be stored.

EU AI Act Art. 50(1) is an obligation on the platform as the provider: the guest must
learn they are talking to a machine. The first version decided that from the
mere existence of an assistant row, and the row is written before the send —
so a reply that Twilio accepted and WhatsApp never delivered counted as the
disclosure having been given, and no later reply repeated it.

That happened in production: the disclosure went out through the
retired sender and came back `undelivered` (63016); every later reply in that
conversation was delivered without it. The guest was never told.

Delivery is only known afterwards, from Twilio's status callback — accepting
the message says nothing. So the disclosure is owed until a message carrying it
is confirmed delivered.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppConversation, WhatsAppMessage
from app.services.concierge_service import AI_DISCLOSURE, needs_ai_disclosure


@pytest.fixture()
def conversation(db) -> WhatsAppConversation:
    restaurant = Restaurant(
        owner_id=None,
        slug="bar-disclosure",
        name="Bar Disclosure",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    # owner_id is NOT NULL in production; tests only need the FK target to exist.
    restaurant.owner_id = "owner-disclosure"
    db.add(restaurant)
    db.flush()
    conv = WhatsAppConversation(
        restaurant_id=restaurant.id, customer_phone="+34600111222"
    )
    db.add(conv)
    db.commit()
    return conv


def reply(db, conv, *, text: str, delivery_status: str | None, sid: str | None = None):
    msg = WhatsAppMessage(
        conversation_id=conv.id,
        role="assistant",
        content=text,
        twilio_sid=sid,
        delivery_status=delivery_status,
        created_at=datetime.now(timezone.utc),
    )
    db.add(msg)
    db.commit()
    return msg


class TestDisclosureIsOwedUntilDelivered:
    def test_owed_on_a_conversation_with_no_replies_yet(self, db, conversation):
        assert needs_ai_disclosure(db, conversation) is True

    def test_still_owed_when_the_disclosure_reply_was_undelivered(
        self, db, conversation
    ):
        # The exact production case: stored, accepted by Twilio, never delivered.
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status="undelivered",
        )

        assert needs_ai_disclosure(db, conversation) is True

    def test_still_owed_while_delivery_is_unconfirmed(self, db, conversation):
        # No callback yet (or a message sent before we tracked status at all).
        reply(db, conversation, text=f"{AI_DISCLOSURE}\n\nHola", delivery_status=None)

        assert needs_ai_disclosure(db, conversation) is True

    def test_still_owed_when_delivered_replies_never_carried_it(self, db, conversation):
        # Replies are getting through, but none of them told the guest anything.
        reply(
            db,
            conversation,
            text="¡Hola de nuevo! ¿Quieres reservar?",
            delivery_status="delivered",
        )

        assert needs_ai_disclosure(db, conversation) is True

    def test_settled_once_a_carrying_reply_is_delivered(self, db, conversation):
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status="delivered",
        )

        assert needs_ai_disclosure(db, conversation) is False

    def test_read_counts_as_delivered(self, db, conversation):
        reply(db, conversation, text=f"{AI_DISCLOSURE}\n\nHola", delivery_status="read")

        assert needs_ai_disclosure(db, conversation) is False

    def test_one_undelivered_attempt_does_not_cancel_a_delivered_one(
        self, db, conversation
    ):
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status="undelivered",
        )
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola otra vez",
            delivery_status="delivered",
        )

        assert needs_ai_disclosure(db, conversation) is False

    def test_each_conversation_is_owed_its_own_disclosure(self, db, conversation):
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status="delivered",
        )
        other = WhatsAppConversation(
            restaurant_id=conversation.restaurant_id, customer_phone="+34600999888"
        )
        db.add(other)
        db.commit()

        assert needs_ai_disclosure(db, other) is True


@pytest.fixture()
def signed(monkeypatch):
    """Accept the request as genuinely Twilio-signed.

    The signature guard itself is covered in test_whatsapp_signature.py; these
    tests are about what the endpoint does with a valid call.
    """
    monkeypatch.setattr(
        "app.routers.webhooks_whatsapp._validate_twilio_signature",
        lambda request, body: True,
    )


@pytest.mark.usefixtures("signed")
class TestStatusCallback:
    """Twilio reports the real outcome here; without it nothing above can work."""

    def test_records_the_outcome_against_the_message(self, client, db, conversation):
        msg = reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status=None,
            sid="SM-delivery-1",
        )

        res = client.post(
            "/webhooks/whatsapp/status",
            data={
                "MessageSid": "SM-delivery-1",
                "MessageStatus": "undelivered",
                "ErrorCode": "63016",
            },
        )

        assert res.status_code == 200
        db.refresh(msg)
        assert msg.delivery_status == "undelivered"

    def test_a_delivered_callback_settles_the_disclosure(
        self, client, db, conversation
    ):
        reply(
            db,
            conversation,
            text=f"{AI_DISCLOSURE}\n\nHola",
            delivery_status="sent",
            sid="SM-delivery-2",
        )

        client.post(
            "/webhooks/whatsapp/status",
            data={"MessageSid": "SM-delivery-2", "MessageStatus": "delivered"},
        )

        assert needs_ai_disclosure(db, conversation) is False

    def test_an_unknown_sid_is_acknowledged_not_an_error(self, client):
        # Twilio retries on non-2xx. A status for a message we do not have —
        # another environment, a deleted conversation — must not cause retries.
        res = client.post(
            "/webhooks/whatsapp/status",
            data={"MessageSid": "SM-not-ours", "MessageStatus": "delivered"},
        )

        assert res.status_code == 200


class TestSendReportsTheSid:
    """Without the SID coming back, no callback can ever be matched to a row."""

    def _twilio(self, monkeypatch, api_url: str):
        from app.core.config import settings

        monkeypatch.setattr(settings, "WHATSAPP_ENABLED", True, raising=False)
        monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "AC-test", raising=False)
        monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "token", raising=False)
        monkeypatch.setattr(
            settings, "TWILIO_WHATSAPP_FROM", "whatsapp:+34600000000", raising=False
        )
        monkeypatch.setattr(settings, "API_URL", api_url, raising=False)
        client = MagicMock()
        client.messages.create.return_value = MagicMock(sid="SM-new", status="queued")
        return client

    def test_returns_the_sid_and_asks_twilio_for_status_updates(self, monkeypatch):
        from app.services import whatsapp_service

        twilio = self._twilio(monkeypatch, "https://api.example.com")
        with patch("twilio.rest.Client", return_value=twilio):
            sid = whatsapp_service._send("+34600111222", "Hola")

        assert sid == "SM-new"
        kwargs = twilio.messages.create.call_args.kwargs
        assert (
            kwargs["status_callback"]
            == "https://api.example.com/webhooks/whatsapp/status"
        )

    def test_omits_the_callback_when_the_api_is_not_publicly_reachable(
        self, monkeypatch
    ):
        # Twilio rejects a localhost callback, which would take the whole send
        # down with it — losing the reply to save the status is a bad trade.
        from app.services import whatsapp_service

        twilio = self._twilio(monkeypatch, "http://localhost:8000")
        with patch("twilio.rest.Client", return_value=twilio):
            sid = whatsapp_service._send("+34600111222", "Hola")

        assert sid == "SM-new"
        assert "status_callback" not in twilio.messages.create.call_args.kwargs
