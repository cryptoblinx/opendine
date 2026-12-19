"""The restaurant is emailed when the concierge hands a conversation to its staff.

Before, escalating only flipped the conversation to "escalated" and told the
model it had worked: nobody at the restaurant was told, so the diner waited on a
person who did not know they were being waited for.

The email is best effort. The conversation is already escalated by then, and a
send that fails must not turn the diner's turn into an error.
"""

import logging

from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppConversation
from app.services import concierge_service
from app.services.concierge_service import execute_tool, find_or_create_user

REASON = "Quiere reservar el salón privado para 30 personas"


def _setup(db, restaurant):
    venue = db.get(Restaurant, restaurant["id"])
    venue.email = "sala@example.com"
    diner = find_or_create_user(db, "+34600000888")
    conversation = WhatsAppConversation(
        restaurant_id=venue.id, customer_phone="+34600000888", user_id=diner.id
    )
    db.add(conversation)
    db.flush()
    return venue, diner, conversation


def _escalate(db, venue, diner, conversation, **kwargs):
    return execute_tool(
        db,
        venue,
        diner,
        conversation,
        "escalate_to_staff",
        {"reason": REASON},
        **kwargs,
    )


class TestEscalationEmailsTheRestaurant:
    def test_one_email_with_recipient_reason_channel_and_reference(
        self, db, restaurant, monkeypatch
    ):
        calls = []
        monkeypatch.setattr(
            concierge_service,
            "email_concierge_escalation",
            lambda *args, **kwargs: calls.append(args),
        )
        venue, diner, conversation = _setup(db, restaurant)

        result = _escalate(db, venue, diner, conversation, source="voice")

        assert calls == [
            ("sala@example.com", venue.name, REASON, "voice", conversation.id)
        ]
        assert result["escalated"] is True
        assert conversation.status == "escalated"

    def test_a_chat_escalation_names_whatsapp_as_the_channel(
        self, db, restaurant, monkeypatch
    ):
        calls = []
        monkeypatch.setattr(
            concierge_service,
            "email_concierge_escalation",
            lambda *args, **kwargs: calls.append(args),
        )
        venue, diner, conversation = _setup(db, restaurant)

        _escalate(db, venue, diner, conversation)

        assert len(calls) == 1
        assert calls[0][3] == "whatsapp"

    def test_without_a_restaurant_email_it_goes_to_the_owner(
        self, db, restaurant, monkeypatch
    ):
        calls = []
        monkeypatch.setattr(
            concierge_service,
            "email_concierge_escalation",
            lambda *args, **kwargs: calls.append(args),
        )
        venue, diner, conversation = _setup(db, restaurant)
        venue.email = None

        _escalate(db, venue, diner, conversation)

        assert calls[0][0] == venue.owner.email


class TestAFailingEmailChangesNothingElse:
    def test_the_conversation_stays_escalated_and_the_error_is_logged(
        self, db, restaurant, monkeypatch, caplog
    ):
        def boom(*args):
            raise RuntimeError("resend unreachable")

        monkeypatch.setattr(concierge_service, "email_concierge_escalation", boom)
        venue, diner, conversation = _setup(db, restaurant)

        with caplog.at_level(logging.ERROR, logger=concierge_service.logger.name):
            result = _escalate(db, venue, diner, conversation)  # must not raise

        assert conversation.status == "escalated"
        assert result["escalated"] is True
        failures = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert len(failures) == 1
        assert conversation.id in failures[0].getMessage()
