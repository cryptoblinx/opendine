"""A failed email or WhatsApp send is retried when that is safe, never twice-sent.

Originally each send was one call: a Resend timeout or a Twilio 503 lost
the message, with only a log line to show for it. Now a transient failure
(network, 429, an upstream 5xx) gets up to three attempts in all. A refusal
(4xx) is final. A retry must never deliver the message a second time:

- Resend takes an Idempotency-Key, so even a timeout after Resend accepted the
  email is safe to retry: the same key never sends twice.
- Twilio has no such key, so only failures that prove no message was created
  are retried: the connection never opened, or 429/502/503/504. A read timeout
  is NOT retried: Twilio may already have created the message.
"""

from unittest.mock import MagicMock, patch

import httpx
import pytest
import requests
from twilio.base.exceptions import TwilioRestException

from app.core.config import settings
from app.services import email_service, outbound_retry, whatsapp_service


class _Response:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text


@pytest.fixture()
def waits(monkeypatch) -> list[float]:
    recorded: list[float] = []
    monkeypatch.setattr(outbound_retry, "_sleep", recorded.append)
    return recorded


# ─── Email (Resend) ───────────────────────────────────────────────────────────


@pytest.fixture()
def resend(monkeypatch):
    """Resend answers each call with the next outcome; returns the calls made."""
    monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "test-key")
    calls: list[dict] = []
    outcomes: list = []

    def fake_post(url, **kwargs):
        calls.append(kwargs)
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return _Response(outcome)

    monkeypatch.setattr(email_service.httpx, "post", fake_post)

    def answer(*sequence):
        outcomes.extend(sequence)
        return calls

    return answer


def _send_email() -> bool:
    return email_service._send_email(
        event="test_event",
        to_email="ana@example.com",
        subject="Asunto",
        html="<p>Hola</p>",
    )


class TestAnEmail:
    def test_a_timeout_is_retried_with_the_same_idempotency_key(self, resend, waits):
        calls = resend(httpx.ReadTimeout("slow"), 200)

        assert _send_email() is True

        assert len(calls) == 2
        keys = {c["headers"]["Idempotency-Key"] for c in calls}
        assert len(keys) == 1 and keys != {""}
        assert waits == [0.5]

    def test_a_rate_limit_is_retried(self, resend, waits):
        calls = resend(429, 200)

        assert _send_email() is True
        assert len(calls) == 2

    def test_an_outage_gives_up_after_three_attempts(self, resend, waits):
        calls = resend(503, 503, 503)

        assert _send_email() is False
        assert len(calls) == 3
        assert waits == [0.5, 1.5]

    def test_a_refusal_is_not_retried(self, resend, waits):
        calls = resend(422)

        assert _send_email() is False
        assert len(calls) == 1
        assert waits == []

    def test_an_unexpected_error_is_not_retried(self, resend, waits):
        calls = resend(RuntimeError("bug"))

        assert _send_email() is False
        assert len(calls) == 1

    def test_two_emails_never_share_a_key(self, resend, waits):
        calls = resend(200, 200)

        _send_email()
        _send_email()

        assert (
            calls[0]["headers"]["Idempotency-Key"]
            != calls[1]["headers"]["Idempotency-Key"]
        )


# ─── WhatsApp (Twilio) ────────────────────────────────────────────────────────


@pytest.fixture()
def twilio(monkeypatch):
    monkeypatch.setattr(settings, "WHATSAPP_ENABLED", True, raising=False)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", "AC-test", raising=False)
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "token", raising=False)
    monkeypatch.setattr(
        settings, "TWILIO_WHATSAPP_FROM", "whatsapp:+34600000000", raising=False
    )
    monkeypatch.setattr(settings, "API_URL", "http://localhost:8000", raising=False)
    client = MagicMock()
    with patch("twilio.rest.Client", return_value=client):
        yield client


def _sent(sid: str = "SM-ok") -> MagicMock:
    return MagicMock(sid=sid, status="queued")


def _twilio_error(status: int) -> TwilioRestException:
    return TwilioRestException(status, "https://api.twilio.com/Messages.json")


def _send_whatsapp() -> str | None:
    return whatsapp_service._send("+34600111222", "Hola")


class TestAWhatsApp:
    def test_an_unavailable_twilio_is_retried(self, twilio, waits):
        twilio.messages.create.side_effect = [_twilio_error(503), _sent()]

        assert _send_whatsapp() == "SM-ok"
        assert twilio.messages.create.call_count == 2
        assert waits == [0.5]

    def test_a_rate_limit_is_retried(self, twilio, waits):
        twilio.messages.create.side_effect = [_twilio_error(429), _sent()]

        assert _send_whatsapp() == "SM-ok"

    def test_a_connection_that_never_opened_is_retried(self, twilio, waits):
        twilio.messages.create.side_effect = [
            requests.exceptions.ConnectTimeout("no route"),
            _sent(),
        ]

        assert _send_whatsapp() == "SM-ok"

    def test_a_read_timeout_is_not_retried(self, twilio, waits):
        # Twilio may already have created the message: a retry could send it twice.
        twilio.messages.create.side_effect = requests.exceptions.ReadTimeout("slow")

        with pytest.raises(requests.exceptions.ReadTimeout):
            _send_whatsapp()
        assert twilio.messages.create.call_count == 1

    def test_a_server_error_is_not_retried(self, twilio, waits):
        # A 500 may come after the message was created.
        twilio.messages.create.side_effect = _twilio_error(500)

        with pytest.raises(TwilioRestException):
            _send_whatsapp()
        assert twilio.messages.create.call_count == 1

    def test_a_refusal_is_not_retried(self, twilio, waits):
        twilio.messages.create.side_effect = _twilio_error(400)

        with pytest.raises(TwilioRestException):
            _send_whatsapp()
        assert twilio.messages.create.call_count == 1
        assert waits == []

    def test_an_outage_gives_up_after_three_attempts(self, twilio, waits):
        twilio.messages.create.side_effect = [_twilio_error(503)] * 3

        with pytest.raises(TwilioRestException):
            _send_whatsapp()
        assert twilio.messages.create.call_count == 3
        assert waits == [0.5, 1.5]
