"""Thinking and sending are two jobs, and voice only wants the first.

`process_inbound_message` did both in one function, so a voice call had no way
to get a reply out of the concierge without a WhatsApp message going out with
it. The split is behaviour-preserving on purpose: the chat is live.
"""

from unittest.mock import MagicMock, patch

import pytest

from app.models.restaurant import Restaurant
from app.models.user import User
from app.models.whatsapp import WhatsAppConversation, WhatsAppMessage
from app.services import concierge_service


@pytest.fixture()
def setup(db):
    restaurant = Restaurant(
        slug="bar-generate",
        name="Bar Generate",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    restaurant.owner_id = "owner-generate"
    db.add(restaurant)
    db.flush()
    user = User(
        email="guest-generate@example.com",
        hashed_password="x",
        full_name="Guest",
    )
    db.add(user)
    db.flush()
    conv = WhatsAppConversation(
        restaurant_id=restaurant.id, customer_phone="+34600222333"
    )
    db.add(conv)
    db.commit()
    return restaurant, user, conv


def _claude_says(text: str) -> MagicMock:
    block = MagicMock()
    block.type = "text"
    block.text = text
    response = MagicMock()
    response.content = [block]
    response.usage = MagicMock(
        input_tokens=10,
        output_tokens=5,
        cache_creation_input_tokens=0,
        cache_read_input_tokens=0,
    )
    client = MagicMock()
    client.messages.create.return_value = response
    return client


class TestGenerateReply:
    def test_it_returns_the_reply_text(self, db, setup):
        restaurant, user, conv = setup
        with patch.object(
            concierge_service.anthropic,
            "Anthropic",
            return_value=_claude_says("Tenemos mesa a las 21:00."),
        ):
            reply = concierge_service.generate_reply(
                db, restaurant, user, conv, "¿Tenéis mesa?"
            )

        assert reply == "Tenemos mesa a las 21:00."

    def test_it_sends_nothing(self, db, setup):
        # The whole point of the split: no channel-specific side effect.
        restaurant, user, conv = setup
        with (
            patch.object(
                concierge_service.anthropic,
                "Anthropic",
                return_value=_claude_says("Hola."),
            ),
            patch.object(concierge_service, "_send") as send,
        ):
            concierge_service.generate_reply(db, restaurant, user, conv, "Hola")

        send.assert_not_called()

    def test_it_writes_no_assistant_row(self, db, setup):
        # The assistant row records what was SENT, and that is the caller's job:
        # the WhatsApp path prepends the AI disclosure to it.
        restaurant, user, conv = setup
        with patch.object(
            concierge_service.anthropic, "Anthropic", return_value=_claude_says("Hola.")
        ):
            concierge_service.generate_reply(db, restaurant, user, conv, "Hola")

        assistant_rows = (
            db.query(WhatsAppMessage)
            .filter(
                WhatsAppMessage.conversation_id == conv.id,
                WhatsAppMessage.role == "assistant",
            )
            .count()
        )
        assert assistant_rows == 0

    def test_it_caches_the_turn_for_the_next_one(self, db, setup):
        restaurant, user, conv = setup
        with patch.object(
            concierge_service.anthropic, "Anthropic", return_value=_claude_says("Hola.")
        ):
            concierge_service.generate_reply(db, restaurant, user, conv, "Hola")

        assert conv.metadata_json is not None
        assert "Hola." in conv.metadata_json


class TestTheChatStillGoesThroughIt:
    def test_process_inbound_message_calls_generate_reply(self, db, setup):
        restaurant, _, _ = setup
        with (
            patch.object(
                concierge_service, "generate_reply", return_value="Listo."
            ) as generate,
            patch.object(concierge_service, "_send", return_value="SM1"),
        ):
            concierge_service.process_inbound_message(
                db, restaurant, "+34600222333", "Hola"
            )

        generate.assert_called_once()

    def test_the_chat_still_sends_what_it_stored(self, db, setup):
        restaurant, _, _ = setup
        with (
            patch.object(concierge_service, "generate_reply", return_value="Listo."),
            patch.object(concierge_service, "_send", return_value="SM1") as send,
        ):
            concierge_service.process_inbound_message(
                db, restaurant, "+34600222333", "Hola"
            )

        sent_text = send.call_args[0][1]
        stored = (
            db.query(WhatsAppMessage)
            .filter(WhatsAppMessage.role == "assistant")
            .order_by(WhatsAppMessage.created_at.desc())
            .first()
        )
        assert stored is not None
        assert stored.content == sent_text


class TestTheModelIsToldTheLanguageOfTheCall:
    """An English call was answered in Spanish, in an English voice.

    The voice was right — the session was English — and the words were not.
    The model was never told which language the call was in: it saw one English
    sentence after the whole Spanish history of this number's earlier calls and
    chats, under a rule that says "default to Spanish if ambiguous", and carried
    on in Spanish.
    """

    def _system_sent(self, db, setup, source: str, language: str) -> str:
        restaurant, user, conv = setup
        conv.language = language
        db.commit()
        client = _claude_says("Sure.")
        with patch.object(
            concierge_service.anthropic, "Anthropic", return_value=client
        ):
            concierge_service.generate_reply(
                db, restaurant, user, conv, "I'd like a table", source=source
            )
        system = client.messages.create.call_args.kwargs["system"]
        return "\n".join(block["text"] for block in system)

    def test_a_call_names_its_language(self, db, setup):
        system = self._system_sent(db, setup, "voice", "en-US")

        assert "This call is in en-US" in system

    def test_it_outranks_the_history(self, db, setup):
        system = self._system_sent(db, setup, "voice", "en-US")
        rule = system.split("This call is in en-US", 1)[1]

        assert "earlier messages" in rule
        assert "switch_language" in rule

    def test_a_chat_is_not_told_a_call_language(self, db, setup):
        system = self._system_sent(db, setup, "whatsapp", "en-US")

        assert "This call is in" not in system

    def test_a_call_without_a_known_language_names_none(self, db, setup):
        # "es" is the column default, not a language a call was started in.
        system = self._system_sent(db, setup, "voice", "es")

        assert "This call is in" not in system
