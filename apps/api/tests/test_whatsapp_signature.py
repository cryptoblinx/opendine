"""Twilio webhook signature validation fails closed without a token."""

from unittest.mock import MagicMock

from app.core.config import settings
from app.routers.webhooks_whatsapp import _validate_twilio_signature


class TestSignatureFailsClosed:
    def test_rejects_when_no_token_and_not_debug(self, monkeypatch):
        # A prod-like config (DEBUG off) with no token must reject — regardless
        # of whether ENVIRONMENT is set correctly.
        monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")
        monkeypatch.setattr(settings, "DEBUG", False)
        assert _validate_twilio_signature(MagicMock(), b"") is False

    def test_skips_when_no_token_and_debug(self, monkeypatch):
        # Local dev (DEBUG on) may post fake payloads without a token.
        monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")
        monkeypatch.setattr(settings, "DEBUG", True)
        assert _validate_twilio_signature(MagicMock(), b"") is True
