"""
Tests for the WhatsApp webhook endpoint and concierge service.
"""

from unittest.mock import MagicMock, patch

from app.models.restaurant import Restaurant


# ─── Webhook logic tests (no TestClient needed) ────────────────────────────


class TestWebhookLogic:
    def test_validate_twilio_signature_no_token_in_debug(self):
        """With no auth token, validation is skipped only in explicit DEBUG.

        Patches `app.core.twilio_signature`, which now owns the function: the
        voice webhook needed the same check, so one copy serves both. The old
        version patched this module's `settings` and leaned on a MagicMock
        making DEBUG accidentally truthy, which proved nothing about the guard.
        The fail-closed half lives in test_webhooks_voice_smoke.py.
        """
        from app.core import twilio_signature

        request = MagicMock()
        with (
            patch.object(twilio_signature.settings, "TWILIO_AUTH_TOKEN", ""),
            patch.object(twilio_signature.settings, "DEBUG", True),
        ):
            assert twilio_signature.validate_twilio_signature(request, b"") is True

    def test_twiml_response_is_xml_not_json(self):
        """Twilio rejects a JSON webhook response with error 12300.

        This returned a dict, which FastAPI served as application/json, so
        every inbound message was logged as an error against the sender even
        though we had handled it. The body is empty by design — replies go out
        over the REST API — but the content type has to be TwiML.
        """
        from app.routers.webhooks_whatsapp import _twiml_response

        result = _twiml_response("")

        assert result.media_type == "text/xml"
        assert b"<Response>" in result.body

    def test_twiml_response_carries_a_body_when_given_one(self):
        from app.routers.webhooks_whatsapp import _twiml_response

        assert (
            b"<Message>hola</Message>"
            in _twiml_response("<Message>hola</Message>").body
        )


# ─── Concierge service unit tests ───────────────────────────────────────────


class TestConversationManagement:
    def test_find_or_create_user_new(self, db):
        """Creates a ghost user when phone is unknown."""
        from app.services.concierge_service import find_or_create_user

        user = find_or_create_user(db, "+34666999888")
        assert user.phone == "+34666999888"
        assert user.full_name == "WhatsApp Guest"
        assert user.role == "diner"
        assert "@wa.placeholder.example.com" in user.email

    def test_find_or_create_user_reuses_the_whatsapp_placeholder(self, db):
        """Returns the placeholder the concierge made for this phone earlier."""
        from app.services.concierge_service import find_or_create_user

        first = find_or_create_user(db, "+34666777666")

        assert find_or_create_user(db, "+34666777666").id == first.id

    def test_find_or_create_user_ignores_a_registered_account_with_that_phone(self, db):
        """A typed-in phone proves nothing: the concierge never adopts that account.

        This test used to assert the opposite, and that was the hole: anyone
        could put another person's number on their profile and become them.
        """
        from app.models.user import User
        from app.services.concierge_service import find_or_create_user

        existing = User(
            email="existing@example.com",
            hashed_password="hashed",
            full_name="Existing User",
            phone="+34666777666",
            role="diner",
        )
        db.add(existing)
        db.flush()

        user = find_or_create_user(db, "+34666777666")
        assert user.id != existing.id
        assert user.full_name == "WhatsApp Guest"

    def test_get_or_create_conversation_new(self, db):
        """Creates a new conversation when none exists."""
        from app.services.concierge_service import (
            find_or_create_user,
            get_or_create_conversation,
        )

        user = find_or_create_user(db, "+34666999777")

        # Create a minimal restaurant
        r = Restaurant(
            name="Test",
            slug="test-conv",
            cuisine_type="spanish",
            price_range=2,
            address="Test St",
            city="Valencia",
            postal_code="46001",
            owner_id=user.id,
            approval_status="approved",
        )
        db.add(r)
        db.flush()

        conv = get_or_create_conversation(db, r.id, "+34666999777", user)
        assert conv.status == "active"
        assert conv.customer_phone == "+34666999777"
        assert conv.restaurant_id == r.id

    def test_get_or_create_conversation_reuses_active(self, db):
        """Reuses an active, non-expired conversation."""
        from app.services.concierge_service import (
            find_or_create_user,
            get_or_create_conversation,
        )

        user = find_or_create_user(db, "+34666999666")
        r = Restaurant(
            name="Test2",
            slug="test-conv2",
            cuisine_type="spanish",
            price_range=2,
            address="Test St 2",
            city="Valencia",
            postal_code="46001",
            owner_id=user.id,
            approval_status="approved",
        )
        db.add(r)
        db.flush()

        conv1 = get_or_create_conversation(db, r.id, "+34666999666", user)
        conv2 = get_or_create_conversation(db, r.id, "+34666999666", user)
        assert conv1.id == conv2.id


# ─── System prompt tests ────────────────────────────────────────────────────


class TestSystemPrompt:
    def test_build_system_prompt(self):
        """System prompt includes restaurant details."""
        from app.services.concierge_service import build_system_prompt

        r = MagicMock()
        r.name = "La Taberna"
        r.city = "Valencia"
        r.address = "Test Street 1"
        r.postal_code = "46001"
        r.phone = "+34666111222"
        r.cuisine_type = "spanish"
        r.price_range = 2
        r.website = "https://demo-bistro.example.com"
        r.reservation_policy = "Call to confirm"
        r.cancellation_policy = "Cancel 2h before"
        r.deposit_required = False
        r.deposit_amount_cents = 0
        r.whatsapp_greeting = None
        r.hours = []

        prompt = build_system_prompt(r, MagicMock())
        assert "La Taberna" in prompt
        assert "Valencia" in prompt
        assert "spanish" in prompt
        assert "Test Street 1" in prompt

    def test_build_system_prompt_with_greeting(self):
        """Custom greeting is included when set."""
        from app.services.concierge_service import build_system_prompt

        r = MagicMock()
        r.name = "La Taberna"
        r.city = "Valencia"
        r.address = "Test Street 1"
        r.postal_code = "46001"
        r.phone = "+34666111222"
        r.cuisine_type = "spanish"
        r.price_range = 2
        r.website = None
        r.reservation_policy = None
        r.cancellation_policy = None
        r.deposit_required = False
        r.deposit_amount_cents = 0
        r.whatsapp_greeting = "Bienvenido a nuestro restaurante!"
        r.hours = []

        prompt = build_system_prompt(r, MagicMock())
        assert "Bienvenido a nuestro restaurante!" in prompt


# ─── Message history building ───────────────────────────────────────────────


class TestMessageHistory:
    def test_build_claude_messages(self):
        """Converts DB messages to Claude message format."""
        from app.services.concierge_service import build_claude_messages

        conv = MagicMock()
        msg1 = MagicMock()
        msg1.role = "customer"
        msg1.content = "Hola"
        msg1.tool_name = None

        msg2 = MagicMock()
        msg2.role = "assistant"
        msg2.content = "Hola! ¿En qué puedo ayudarte?"
        msg2.tool_name = None

        conv.messages = [msg1, msg2]

        messages = build_claude_messages(conv)
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[0]["content"] == "Hola"
        assert messages[1]["role"] == "assistant"
