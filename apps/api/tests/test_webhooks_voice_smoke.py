"""A call that says one fixed phrase.

Whether a WhatsApp call can reach us at all depends on Meta and Twilio, not on
our code. This endpoint is the cheapest way to find out, and it stays after the
real agent ships: when voice breaks, it answers "is it us or is it them?".
"""

from unittest.mock import patch

from app.routers.webhooks_voice import SMOKE_PHRASE


class TestTheSmokeEndpoint:
    def test_it_answers_with_twiml_that_says_the_phrase(self, client):
        with patch(
            "app.routers.webhooks_voice.validate_twilio_signature", return_value=True
        ):
            response = client.post("/webhooks/voice/smoke", data={"CallSid": "CA123"})

        assert response.status_code == 200
        assert "xml" in response.headers["content-type"]
        assert response.text.startswith("<?xml")
        assert "<Response>" in response.text
        assert SMOKE_PHRASE in response.text

    def test_the_phrase_is_spoken_in_spanish(self, client):
        with patch(
            "app.routers.webhooks_voice.validate_twilio_signature", return_value=True
        ):
            response = client.post("/webhooks/voice/smoke", data={"CallSid": "CA123"})

        assert 'language="es-ES"' in response.text

    def test_a_forged_request_is_rejected(self, client):
        with patch(
            "app.routers.webhooks_voice.validate_twilio_signature", return_value=False
        ):
            response = client.post("/webhooks/voice/smoke", data={"CallSid": "CA123"})

        assert response.status_code == 403

    def test_the_phrase_does_not_claim_to_be_a_person(self):
        # The smoke phrase is spoken by a machine to whoever calls the live
        # number, so Art. 50 applies to it too, test or not.
        assert "inteligencia artificial" in SMOKE_PHRASE.lower()


class TestTheSharedValidator:
    def test_the_whatsapp_webhook_uses_the_same_one(self):
        # Moving it must not leave two copies to drift apart.
        from app.core.twilio_signature import validate_twilio_signature
        from app.routers import webhooks_whatsapp

        assert webhooks_whatsapp._validate_twilio_signature is validate_twilio_signature

    def test_it_fails_closed_without_a_token(self):
        from app.core import twilio_signature

        request = object()
        with (
            patch.object(twilio_signature.settings, "TWILIO_AUTH_TOKEN", ""),
            patch.object(twilio_signature.settings, "DEBUG", False),
        ):
            assert twilio_signature.validate_twilio_signature(request, b"") is False
