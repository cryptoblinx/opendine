"""The call, before the agent takes over.

Three live calls settled the design. Switching language mid-session does not
move the voice: the session switch was sent and acknowledged, every turn was
tagged with its own `lang`, and English still came out of a Spanish mouth.
Twilio honours the language set before the first word, so the call now settles
it up front — a sentence offering another language, and a keypad menu for
whoever wants one.

The disclosure still comes first. Art. 50 is about the caller knowing they are
talking to a machine, and they hear it before anything else.
"""

from unittest.mock import patch

import pytest

from app.core.config import settings
from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber
from app.routers.webhooks_voice import (
    LANGUAGE_BY_DIGIT,
    LANGUAGE_MENU,
    LANGUAGE_OFFER,
    NO_AGENT_PHRASE,
    RELAY_GREETING,
    VOICE_DISCLOSURE,
)

LIVE_NUMBER = "+34647732450"


def _wire(db, slug: str, phone: str, **kwargs) -> Restaurant:
    r = Restaurant(
        slug=slug,
        name=kwargs.pop("name", "Bar Relay"),
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
        **kwargs,
    )
    r.owner_id = "owner-relay"
    db.add(r)
    db.flush()
    db.add(WhatsAppNumber(restaurant_id=r.id, phone_number=phone))
    db.commit()
    return r


@pytest.fixture(autouse=True)
def ai_configured(monkeypatch):
    """The agent answers only when an Anthropic key is set."""
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key-not-real")


@pytest.fixture()
def voice_restaurant(db) -> Restaurant:
    return _wire(db, slug="bar-relay", phone=LIVE_NUMBER)


def _post(client, path: str, to=LIVE_NUMBER, **data):
    with patch(
        "app.routers.webhooks_voice.validate_twilio_signature", return_value=True
    ):
        return client.post(
            path,
            data={"CallSid": "CA-relay-1", "To": to, "From": "+34600333444", **data},
        )


class TestTheCallerIsToldFirst:
    def test_the_disclosure_is_said_before_anything_else(
        self, client, voice_restaurant
    ):
        body = _post(client, "/webhooks/voice/incoming").text

        assert "inteligencia artificial" in body
        assert body.index("inteligencia artificial") < body.index("pulse uno")

    def test_it_names_the_restaurant(self, client, voice_restaurant):
        assert "Bar Relay" in _post(client, "/webhooks/voice/incoming").text

    def test_it_mentions_the_transcript(self):
        assert "transcribe" in VOICE_DISCLOSURE.lower()

    def test_the_language_offer_is_one_sentence_not_a_menu(self):
        # Nineteen in twenty callers speak Spanish. Reading them seven options
        # costs every one of them twenty seconds.
        assert LANGUAGE_OFFER.count(".") <= 2
        assert len(LANGUAGE_OFFER) < 120

    def test_the_offer_is_also_made_in_english(self):
        # Someone who speaks no Spanish has to understand the way out.
        assert "press one" in LANGUAGE_OFFER.lower()


class TestSayingNothingMeansSpanish:
    def test_the_gather_falls_through_to_connect(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/incoming").text

        assert "<Redirect" in body
        assert "/webhooks/voice/connect" in body

    def test_it_waits_only_a_moment(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/incoming").text

        assert 'timeout="3"' in body

    def test_connect_without_a_digit_starts_in_spanish(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/connect").text

        assert 'language="es-ES"' in body
        assert RELAY_GREETING["es-ES"] in body


class TestTheMenuIsOnlyForWhoeverAsks:
    def test_pressing_one_reads_the_menu(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/language", Digits="1").text

        assert "English" in body
        assert "<Gather" in body

    def test_pressing_anything_else_goes_straight_to_spanish(
        self, client, voice_restaurant
    ):
        body = _post(client, "/webhooks/voice/language", Digits="7").text

        assert "<Redirect" in body
        assert "English" not in body

    def test_saying_nothing_goes_straight_to_spanish(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/language").text

        assert "<Redirect" in body

    def test_the_menu_uses_keys_not_speech(self):
        # Twilio charges 0.02 $ per speech recognition — more than all the
        # synthesised speech in the call — and a keypress cannot be misheard.
        body_menu = LANGUAGE_MENU.lower()
        assert "press one" in body_menu or "pulse" in body_menu

    def test_each_option_is_offered_in_its_own_language(self):
        # "Para francés pulse dos", said in Spanish, is no use to someone who
        # only speaks French.
        for fragment in ("français", "Deutsch", "italiano", "Nederlands", "русского"):
            assert fragment in LANGUAGE_MENU


class TestTheChosenLanguageStarts:
    @pytest.mark.parametrize("digit, code", sorted(LANGUAGE_BY_DIGIT.items()))
    def test_a_digit_starts_the_agent_in_that_language(
        self, client, voice_restaurant, digit, code
    ):
        body = _post(client, "/webhooks/voice/connect", Digits=digit).text

        assert f'language="{code}"' in body
        assert RELAY_GREETING[code] in body

    def test_the_greeting_is_in_the_chosen_language(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/connect", Digits="1").text

        assert "How can I help you?" in body
        assert "¿En qué puedo ayudarle?" not in body

    def test_an_unknown_digit_falls_back_to_spanish(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/connect", Digits="9").text

        assert 'language="es-ES"' in body

    def test_the_language_is_set_before_the_first_word(self, client, voice_restaurant):
        # The whole reason for this design: mid-session switching did not move
        # the voice across three live calls.
        body = _post(client, "/webhooks/voice/connect", Digits="2").text

        assert 'language="fr-FR"' in body
        assert "<ConversationRelay" in body


class TestTheOpeningSpeaksWithTheRightVoice:
    """The first fifteen seconds were Twilio's default voice reading Spanish,
    English, French and Russian alike — the robotic part of the call."""

    def test_the_english_half_of_the_offer_is_said_in_english(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(settings, "VOICE_RELAY_VOICES", "")
        body = _post(client, "/webhooks/voice/incoming").text

        assert '<Say language="es-ES">' in body
        assert (
            'language="en-US" voice="Polly.Joanna">For another language, press one.'
            in body
        )

    def test_without_a_voice_setting_spanish_keeps_the_account_default(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(settings, "VOICE_RELAY_VOICES", "")
        body = _post(client, "/webhooks/voice/incoming").text

        assert '<Say language="es-ES">Hola, ha llamado a Bar Relay' in body

    def test_the_agent_voice_also_says_the_opening(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(
            settings, "VOICE_RELAY_VOICES", "es-ES=Xj1OOa85CcJ7mNrqTmBx-v4-0.35_0.8"
        )
        body = _post(client, "/webhooks/voice/incoming").text

        assert 'language="es-ES" voice="ElevenLabs.Xj1OOa85CcJ7mNrqTmBx">Hola' in body

    def test_each_menu_option_has_its_own_language_and_a_voice_that_speaks_it(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(settings, "VOICE_RELAY_VOICES", "")
        body = _post(client, "/webhooks/voice/language", Digits="1").text

        for language, voice, text in (
            ("fr-FR", "Polly.Celine", "Pour le français"),
            ("nl-NL", "Polly.Lotte", "Voor Nederlands"),
            ("ru-RU", "Polly.Tatyana", "Для русского"),
        ):
            assert f'<Say language="{language}" voice="{voice}">{text}' in body
        assert body.count("<Say ") == 7

    def test_the_no_agent_phrase_uses_the_english_voice(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(
            settings, "VOICE_RELAY_VOICES", "en-US=abcdefghij0123456789-v4"
        )
        body = _post(client, "/webhooks/voice/incoming", to="+34000000000").text

        assert 'voice="ElevenLabs.abcdefghij0123456789"' in body
        assert NO_AGENT_PHRASE in body


class TestTheVoiceCanBePinnedPerLanguage:
    """Option A of the voice gate: a curated ElevenLabs
    voice per language, on the v4 model, instead of Twilio's default. Per language,
    never one voice for the relay, so an English call cannot speak through a
    Spanish mouth — the bug the unpinned design was protecting against."""

    def test_without_a_setting_twilio_picks_its_default(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(settings, "VOICE_RELAY_VOICES", "")
        assert " voice=" not in _post(client, "/webhooks/voice/connect").text

    def test_each_language_gets_its_own_voice_or_none(
        self, client, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(
            settings,
            "VOICE_RELAY_VOICES",
            "es-ES=Xj1OOa85CcJ7mNrqTmBx-v4, en-US=UgBBYS2sOqTuMpoF3BR0-v4-0.35_0.8",
        )
        spanish = _post(client, "/webhooks/voice/connect").text
        english = _post(client, "/webhooks/voice/connect", Digits="1").text
        french = _post(client, "/webhooks/voice/connect", Digits="2").text

        assert 'voice="Xj1OOa85CcJ7mNrqTmBx-v4"' in spanish
        assert 'voice="UgBBYS2sOqTuMpoF3BR0-v4-0.35_0.8"' in english
        assert " voice=" not in french and 'language="fr-FR"' in french

    def test_a_malformed_setting_is_dropped_not_fatal(self, monkeypatch):
        monkeypatch.setattr(
            settings, "VOICE_RELAY_VOICES", "garbage, =x, es-ES=, fr-FR=abc-v4"
        )
        assert settings.relay_voices == {"fr-FR": "abc-v4"}


class TestTheRelayIsConfiguredToListen:
    def test_it_uses_deepgram(self, client, voice_restaurant):
        assert (
            'transcriptionProvider="Deepgram"'
            in _post(client, "/webhooks/voice/connect").text
        )

    def test_a_pause_for_thought_does_not_end_the_turn(self, client, voice_restaurant):
        from app.routers.webhooks_voice import SPEECH_TIMEOUT_MS

        assert 1000 <= SPEECH_TIMEOUT_MS <= 5000
        assert (
            f'speechTimeout="{SPEECH_TIMEOUT_MS}"'
            in _post(client, "/webhooks/voice/connect").text
        )

    def test_an_mm_hm_does_not_interrupt(self, client, voice_restaurant):
        assert (
            'ignoreBackchannel="true"' in _post(client, "/webhooks/voice/connect").text
        )

    def test_it_asks_to_be_told_when_it_finished_speaking(
        self, client, voice_restaurant
    ):
        assert "tokens-played" in _post(client, "/webhooks/voice/connect").text

    def test_no_voice_is_pinned(self, client, voice_restaurant):
        # A pinned Spanish voice is what read English in a Spanish accent.
        # Twilio has a default ElevenLabs voice for every language on the menu
        # and picks the one for the call's language when `voice` is absent.
        for digits in (None, "1", "2", "3", "4", "5", "6"):
            data = {"Digits": digits} if digits else {}
            body = _post(client, "/webhooks/voice/connect", **data).text

            assert " voice=" not in body
            assert "<Language" not in body

    def test_it_speaks_with_elevenlabs(self, client, voice_restaurant):
        body = _post(client, "/webhooks/voice/connect", Digits="1").text

        assert 'ttsProvider="ElevenLabs"' in body


class TestNoCatalanByVoice:
    """Catalan came off the voice menu.

    Twilio would not transcribe it: Deepgram heard nothing (silence, with its
    default model and with nova-2), and Google was refused outright with
    chirp_2 and chirp_3. Catalan is still answered in writing on WhatsApp.
    """

    def test_it_is_not_offered(self):
        assert "català" not in LANGUAGE_MENU
        assert "ca-ES" not in LANGUAGE_BY_DIGIT.values()

    def test_the_menu_runs_one_to_six_in_order(self):
        assert LANGUAGE_BY_DIGIT == {
            "1": "en-US",
            "2": "fr-FR",
            "3": "de-DE",
            "4": "it-IT",
            "5": "nl-NL",
            "6": "ru-RU",
        }
        assert LANGUAGE_MENU.index("English") < LANGUAGE_MENU.index("français")

    def test_spanish_is_still_the_last_word_of_the_menu(self):
        assert LANGUAGE_MENU.rstrip().endswith("español.")

    def test_the_agent_cannot_switch_a_call_into_it(self):
        from app.routers.voice_stream import SUPPORTED_LANGUAGES

        assert "ca-ES" not in SUPPORTED_LANGUAGES


class TestTheGate:
    def test_without_the_ai_configured_the_caller_hears_a_sentence(
        self, client, db, monkeypatch
    ):
        monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
        _wire(db, slug="bar-no-plan", phone="+34647999999", name="Bar No Plan")

        body = _post(client, "/webhooks/voice/incoming", to="+34647999999").text

        assert NO_AGENT_PHRASE in body
        assert "<Gather" not in body

    def test_it_is_checked_again_at_connect(self, client, db, monkeypatch):
        # A call kept open after the AI was switched off must not slip
        # through on the second request.
        monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
        _wire(db, slug="bar-no-plan-2", phone="+34647999888", name="Bar No Plan")

        body = _post(client, "/webhooks/voice/connect", to="+34647999888").text

        assert NO_AGENT_PHRASE in body
        assert "<ConversationRelay" not in body

    def test_silence_is_never_the_answer(self, client, db):
        body = _post(client, "/webhooks/voice/incoming", to="+34600000000").text

        assert "<Say" in body

    @pytest.mark.parametrize(
        "path",
        [
            "/webhooks/voice/incoming",
            "/webhooks/voice/language",
            "/webhooks/voice/connect",
        ],
    )
    def test_every_step_rejects_a_forged_request(self, client, voice_restaurant, path):
        with patch(
            "app.routers.webhooks_voice.validate_twilio_signature", return_value=False
        ):
            response = client.post(
                path, data={"To": LIVE_NUMBER, "From": "+34600333444"}
            )

        assert response.status_code == 403


class TestTheCap:
    """Past the monthly cap the caller hears a recorded message, never the agent.

    Every ConversationRelay minute is billed (0,07 $/min since the switch to
    ElevenLabs), so an agent that "only takes a message"
    still costs money on every call past the cap, and the cap would bound
    nothing.
    """

    def test_a_capped_restaurant_gets_no_agent(self, client, db, voice_restaurant):
        with patch("app.routers.webhooks_voice.is_capped", return_value=True):
            body = _post(client, "/webhooks/voice/connect").text

        assert "<ConversationRelay" not in body
        assert "<Connect" not in body

    @pytest.mark.parametrize(
        "digit, language", [("", "es-ES"), *sorted(LANGUAGE_BY_DIGIT.items())]
    )
    def test_the_caller_is_sent_to_whatsapp_in_their_language(
        self, client, db, voice_restaurant, digit, language
    ):
        from xml.sax.saxutils import escape

        from app.routers.webhooks_voice import CAPPED_PHRASE

        with patch("app.routers.webhooks_voice.is_capped", return_value=True):
            body = _post(client, "/webhooks/voice/connect", Digits=digit).text

        assert f">{escape(CAPPED_PHRASE[language])}</Say>" in body
        assert "WhatsApp" in CAPPED_PHRASE[language]

    def test_every_language_on_the_menu_has_its_own_message_and_voice(self):
        from app.routers.webhooks_voice import CAPPED_PHRASE, CAPPED_VOICE

        assert set(CAPPED_PHRASE) == set(RELAY_GREETING) == set(CAPPED_VOICE)
        assert len(set(CAPPED_PHRASE.values())) == len(CAPPED_PHRASE)

    @pytest.mark.parametrize(
        "digit, language", [("", "es-ES"), *sorted(LANGUAGE_BY_DIGIT.items())]
    )
    def test_the_message_is_the_whole_call_in_a_voice_that_speaks_it(
        self, client, db, voice_restaurant, digit, language
    ):
        # A <Say> alone, so the call ends after it; with the voice named,
        # because no basic voice speaks Dutch or Russian and a voice that
        # cannot speak the language fails the <Say>: silence, then a hang-up.
        import xml.etree.ElementTree as ET

        from app.routers.webhooks_voice import CAPPED_VOICE

        with patch("app.routers.webhooks_voice.is_capped", return_value=True):
            body = _post(client, "/webhooks/voice/connect", Digits=digit).text

        root = ET.fromstring(body)
        assert [child.tag for child in root] == ["Say"]
        assert root[0].get("voice") == CAPPED_VOICE[language]
        assert root[0].get("language") == language

    def test_an_uncapped_restaurant_still_gets_the_agent(
        self, client, db, voice_restaurant
    ):
        body = _post(client, "/webhooks/voice/connect").text

        assert "<ConversationRelay" in body


def _answered(db, restaurant, count: int) -> None:
    """`count` calls this month, as the stream records them."""
    from app.models.voice_call import VoiceCall

    for i in range(count):
        db.add(VoiceCall(restaurant_id=restaurant.id, call_sid=f"CA-counted-{i}"))
    db.commit()


class TestTheCapCountsRealCalls:
    """The cap read from the calls actually recorded, without patching it."""

    def test_the_two_hundredth_call_still_gets_the_agent(
        self, client, db, voice_restaurant
    ):
        _answered(db, voice_restaurant, 199)

        assert "<ConversationRelay" in _post(client, "/webhooks/voice/connect").text

    def test_after_two_hundred_calls_the_caller_gets_the_message(
        self, client, db, voice_restaurant
    ):
        _answered(db, voice_restaurant, 200)

        body = _post(client, "/webhooks/voice/connect").text

        assert "<ConversationRelay" not in body
        assert "<Say" in body
