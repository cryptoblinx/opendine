"""Without the AI configured, a restaurant still answers a diner once, instead of staying silent."""

from types import SimpleNamespace
from unittest.mock import patch

import app.services.no_ai_reply as nar
from app.core.config import settings
from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber


def setup_function():
    nar._last_reply.clear()


def test_one_reply_per_conversation_per_day():
    assert nar.should_reply("r1", "+34600", now=1000.0) is True
    assert nar.should_reply("r1", "+34600", now=1000.0 + 3600) is False
    assert (
        nar.should_reply("r1", "+34600", now=1000.0 + nar.NO_AI_WINDOW_SECONDS + 1)
        is True
    )


def test_conversations_are_separate():
    assert nar.should_reply("r1", "+34600", now=1.0) is True
    assert nar.should_reply("r1", "+34611", now=2.0) is True
    assert nar.should_reply("r2", "+34600", now=3.0) is True


def test_the_reply_points_to_the_booking_page(monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_URL", "https://app.example.com")
    r = SimpleNamespace(
        slug="arroceria-x", phone="+34 961 000 000", default_locale="en"
    )
    text = nar.reply_text(r)
    assert text.startswith("This number does not take bookings over WhatsApp.")
    assert "https://app.example.com/book/arroceria-x" in text
    assert "+34 961 000 000" in text


def test_the_reply_without_a_phone_still_points_to_the_booking_page(monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_URL", "https://app.example.com")
    text = nar.reply_text(
        SimpleNamespace(slug="arroceria-x", phone=None, default_locale="en")
    )
    assert text.endswith("/book/arroceria-x.")
    assert "call" not in text


def test_the_reply_follows_the_restaurant_language(monkeypatch):
    monkeypatch.setattr(settings, "PUBLIC_URL", "https://app.example.com")
    text = nar.reply_text(
        SimpleNamespace(slug="arroceria-x", phone=None, default_locale="es")
    )
    assert text.startswith("Este número no atiende reservas por WhatsApp.")


def test_send_goes_through_the_whatsapp_sender(monkeypatch):
    sent = []
    monkeypatch.setattr(
        nar.whatsapp_service,
        "_send",
        lambda to, body, **_kwargs: sent.append((to, body)),
    )
    nar.send("+34600", SimpleNamespace(slug="x", phone=None))
    assert sent and sent[0][0] == "+34600" and "/book/x" in sent[0][1]


class TestThroughTheWebhook:
    DINER = "whatsapp:+34600777888"

    def _wire(self, db, slug, phone, **kwargs):
        r = Restaurant(
            slug=slug,
            name="Bar NoAI",
            address="Test Street 1",
            city="Valencia",
            postal_code="46001",
            phone="+34 961 000 000",
        )
        r.owner_id = "owner-noai"
        for key, value in kwargs.items():
            setattr(r, key, value)
        r.is_active = True
        r.whatsapp_enabled = True
        db.add(r)
        db.flush()
        db.add(WhatsAppNumber(restaurant_id=r.id, phone_number=phone))
        db.commit()
        return r

    def _text_it(self, client, db, phone, sent, worker, ai_key=""):
        with (
            patch("app.routers.webhooks_whatsapp.SessionLocal", return_value=db),
            patch(
                "app.routers.webhooks_whatsapp._validate_twilio_signature",
                return_value=True,
            ),
            patch.object(settings, "CONCIERGE_ENABLED", True),
            patch.object(settings, "ANTHROPIC_API_KEY", ai_key),
            patch.object(settings, "PUBLIC_URL", "https://app.example.com"),
            patch("app.routers.webhooks_whatsapp._process_message_background", worker),
            patch(
                "app.services.no_ai_reply.send",
                lambda to, r, **_kwargs: sent.append((to, r)),
            ),
        ):
            response = client.post(
                "/webhooks/whatsapp",
                data={
                    "From": self.DINER,
                    "To": f"whatsapp:{phone}",
                    "Body": "Hola, ¿tenéis mesa?",
                    "MessageSid": "SM-noai",
                },
            )
        assert response.status_code == 200, response.text

    def test_without_the_ai_a_diner_gets_one_pointer(self, client, db):
        from unittest.mock import MagicMock

        self._wire(
            db,
            slug="bar-noai",
            phone="+34600910001",
        )
        sent, worker = [], MagicMock()

        self._text_it(client, db, "+34600910001", sent, worker)
        self._text_it(client, db, "+34600910001", sent, worker)

        assert len(sent) == 1
        to, restaurant = sent[0]
        assert to == "+34600777888"
        # plain values: the session is closed by the time the task runs
        assert isinstance(restaurant, SimpleNamespace)
        assert restaurant.slug == "bar-noai" and restaurant.phone == "+34 961 000 000"
        worker.assert_not_called()

    def test_with_the_ai_configured_there_is_no_pointer(self, client, db):
        from unittest.mock import MagicMock

        self._wire(
            db,
            slug="bar-withai",
            phone="+34600910002",
        )
        sent, worker = [], MagicMock()

        self._text_it(client, db, "+34600910002", sent, worker, ai_key="test-key")

        assert sent == []
        worker.assert_called_once()
