"""A diner must never be left on read when the concierge cannot run.

Observed in production on the first real WhatsApp message: Twilio delivered it,
the signature validated, routing found the restaurant, and then the Anthropic
call returned 400 for an exhausted credit balance. The handler logged it and
returned, so the diner — who has no idea an AI is involved — got silence from a
restaurant they had just messaged.

The failure that caused it is unremarkable and will recur: expired credit, a
rate limit, an upstream outage. What must not recur is the silence.
"""

import pytest

from app.routers import webhooks_whatsapp
from app.services import whatsapp_service

CUSTOMER = "+17865432845"


@pytest.fixture()
def sent(monkeypatch):
    """Capture what would go to Twilio, and make WhatsApp look configured."""
    captured: list[tuple[str, str]] = []
    monkeypatch.setattr(whatsapp_service, "_whatsapp_capable", lambda: True)
    monkeypatch.setattr(
        whatsapp_service,
        "_send",
        lambda to, body, **_kwargs: captured.append((to, body)),
    )
    return captured


class TestConciergeUnavailableMessage:
    def test_includes_the_restaurant_phone_when_known(self, sent):
        body = whatsapp_service.whatsapp_concierge_unavailable(CUSTOMER, "+34960000000")

        assert sent == [(CUSTOMER, body)]
        assert "+34960000000" in body

    def test_still_says_something_useful_without_a_phone(self, sent):
        body = whatsapp_service.whatsapp_concierge_unavailable(CUSTOMER, None)

        assert sent and "+34" not in body
        # No dangling "Llámanos al None".
        assert "None" not in body


class TestBackgroundTaskNotifiesOnFailure:
    def _run(self, monkeypatch, restaurant, boom, db):
        # The background task opens its OWN SessionLocal, which in tests points
        # at an empty database — db.get() then raises "no such table" and every
        # run looks like a concierge failure, including the happy path. Point it
        # at the test session, and neutralise close() so the fixture's
        # transaction survives the task's finally block.
        monkeypatch.setattr(webhooks_whatsapp, "SessionLocal", lambda: db)
        monkeypatch.setattr(db, "close", lambda: None, raising=False)
        monkeypatch.setattr(
            "app.services.concierge_service.process_inbound_message", boom
        )
        webhooks_whatsapp._process_message_background(
            restaurant_id=restaurant["id"],
            customer_phone=CUSTOMER,
            message_body="hola, quiero reservar",
            twilio_sid="SM123",
        )

    def test_a_failing_concierge_still_replies_to_the_diner(
        self, db, monkeypatch, sent, restaurant
    ):
        """The exact production failure, reproduced."""

        def boom(**kwargs):
            raise RuntimeError("credit balance is too low")

        self._run(monkeypatch, restaurant, boom, db)

        assert len(sent) == 1, "the diner was left on read"
        assert sent[0][0] == CUSTOMER

    def test_a_working_concierge_sends_no_apology(
        self, db, monkeypatch, sent, restaurant
    ):
        """The guard must not fire on the happy path — otherwise every answered
        message would be chased by an apology for answering it."""
        self._run(monkeypatch, restaurant, lambda **kwargs: None, db)

        assert sent == []

    def test_a_failing_fallback_does_not_escalate(self, db, monkeypatch, restaurant):
        """If Twilio is down too, the background task must still return.

        Raising here would replace the logged concierge error with a misleading
        Twilio one and lose the actual cause.
        """

        def boom(**kwargs):
            raise RuntimeError("credit balance is too low")

        def twilio_down(to, body, **_kwargs):
            raise RuntimeError("twilio unreachable")

        monkeypatch.setattr(whatsapp_service, "_whatsapp_capable", lambda: True)
        monkeypatch.setattr(whatsapp_service, "_send", twilio_down)

        self._run(monkeypatch, restaurant, boom, db)  # must not raise
