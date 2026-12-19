"""`_send_email` logs the recipient's domain only, never the address."""

import logging

import pytest

from app.core.config import settings
from app.services import email_service

ADDRESS = "ana.lopez@example.com"
MASKED = "to=***@example.com"


class _Response:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text


@pytest.fixture()
def resend_on(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_ENABLED", True)
    monkeypatch.setattr(settings, "RESEND_API_KEY", "test-key")


def _send(to_email: str = ADDRESS) -> bool:
    return email_service._send_email(
        event="test_event", to_email=to_email, subject="Asunto", html="<p>Hola</p>"
    )


@pytest.mark.parametrize(
    "address,masked",
    [
        ("ana.lopez@example.com", "***@example.com"),
        ("ana@sub.example.co.uk", "***@sub.example.co.uk"),
        ("odd@name@example.com", "***@example.com"),
        ("not-an-address", "***"),
        ("trailing@", "***"),
    ],
)
def test_mask_recipient_keeps_only_the_domain(address, masked):
    assert email_service._mask_recipient(address) == masked


def test_a_sent_email_logs_the_masked_recipient(resend_on, monkeypatch, caplog):
    posted = {}

    def fake_post(url, **kwargs):
        posted.update(kwargs)
        return _Response(200)

    monkeypatch.setattr(email_service.httpx, "post", fake_post)
    caplog.set_level(logging.INFO, logger=email_service.logger.name)

    assert _send() is True

    assert posted["json"]["to"] == [ADDRESS]  # the real address still goes to Resend
    assert f"Email attempt event=test_event {MASKED}" in caplog.text
    assert f"Email sent event=test_event {MASKED}" in caplog.text
    assert ADDRESS not in caplog.text


def test_a_rejected_email_logs_the_masked_recipient(resend_on, monkeypatch, caplog):
    monkeypatch.setattr(
        email_service.httpx, "post", lambda *a, **kw: _Response(422, "invalid")
    )
    caplog.set_level(logging.INFO, logger=email_service.logger.name)

    assert _send() is False

    assert (
        f"Email failed event=test_event {MASKED} status=422 body=invalid" in caplog.text
    )
    assert ADDRESS not in caplog.text


def test_a_failed_request_logs_the_masked_recipient(resend_on, monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise RuntimeError("connection reset")

    monkeypatch.setattr(email_service.httpx, "post", boom)
    caplog.set_level(logging.INFO, logger=email_service.logger.name)

    assert _send() is False

    assert f"Email failed event=test_event {MASKED}" in caplog.text
    assert ADDRESS not in caplog.text


def test_a_skipped_email_logs_the_masked_recipient(monkeypatch, caplog):
    monkeypatch.setattr(settings, "EMAIL_ENABLED", False)
    caplog.set_level(logging.INFO, logger=email_service.logger.name)

    assert _send() is False

    assert (
        f"Email skipped event=test_event {MASKED} reason=EMAIL_ENABLED=false"
        in caplog.text
    )
    assert ADDRESS not in caplog.text


def test_a_recipient_without_an_at_sign_is_fully_masked(resend_on, monkeypatch, caplog):
    monkeypatch.setattr(email_service.httpx, "post", lambda *a, **kw: _Response(200))
    caplog.set_level(logging.INFO, logger=email_service.logger.name)

    assert _send("not-an-address") is True

    assert "Email sent event=test_event to=***" in caplog.text
    assert "not-an-address" not in caplog.text
