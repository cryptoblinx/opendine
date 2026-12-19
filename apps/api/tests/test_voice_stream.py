"""The WebSocket side: a spoken turn in, a concierge reply out.

ConversationRelay sends JSON over the socket — `setup` once, then `prompt` per
finished utterance — and speaks back whatever we send as `{"type": "text"}`.
Our side only ever handles text, which is the reason the chat's brain is reused
whole instead of rebuilt.
"""

from unittest.mock import patch

import anyio
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocket, WebSocketDisconnect

from app.main import app
from app.models.restaurant import Restaurant
from app.models.voice_call import VoiceCall
from app.models.whatsapp import WhatsAppNumber


@pytest.fixture()
def client(client):
    """A client that waits for the endpoint to finish when a socket closes.

    The suite's client is entered (`with TestClient(app)`), which keeps one
    event loop for the whole test. On it, leaving a
    `with client.websocket_connect(...)` block asks the endpoint to stop but
    does not wait, so a test that read the database right after hanging up
    raced the endpoint's finally block, which files the outcome and then closes
    the session the test shares with it. The booked and the not-booked outcome
    tests saw `outcome` None in roughly one full-suite run in three, and the
    transcript test once hit "identity map is no longer valid". A client that
    is not entered starts a loop per socket and waits for the endpoint before
    the `with` block exits, so every test in this module reads after it.
    Requesting the suite's client keeps the setup every other test has (its
    database override and the app's lifespan).
    """
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture(autouse=True)
def signed_by_twilio():
    """Every socket in this module is Twilio's.

    The handshake check is proven with the real validator in
    test_voice_stream_requires_twilio.py; here it would only stand between
    each test and the call it is about.
    """
    with patch("app.routers.voice_stream.validate_twilio_websocket", return_value=True):
        yield


def _wire(db, slug: str, phone: str, **kwargs) -> Restaurant:
    r = Restaurant(
        slug=slug,
        name="Bar Stream",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
        **kwargs,
    )
    r.owner_id = "owner-stream"
    db.add(r)
    db.flush()
    db.add(WhatsAppNumber(restaurant_id=r.id, phone_number=phone))
    db.commit()
    return r


@pytest.fixture(autouse=True)
def ai_configured(monkeypatch):
    """The agent answers only when an Anthropic key is set."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key-not-real")


@pytest.fixture()
def voice_restaurant(db) -> Restaurant:
    return _wire(db, slug="bar-stream", phone="+34647732450")


def _setup_msg(call_sid="CA-stream-1", to="+34647732450"):
    return {
        "type": "setup",
        "callSid": call_sid,
        "from": "+34600444555",
        "to": to,
    }


def _session(db):
    """Patch in the test session: the endpoint opens its own with SessionLocal."""
    return patch("app.routers.voice_stream.SessionLocal", return_value=db)


class TestATurn:
    def test_a_prompt_gets_a_spoken_reply(self, client, db, voice_restaurant):
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply",
                return_value="Tenemos mesa a las 21:00.",
            ),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg())
                ws.send_json(
                    {"type": "prompt", "voicePrompt": "¿Tenéis mesa para dos?"}
                )
                reply = ws.receive_json()

        assert reply["type"] == "text"
        assert reply["token"] == "Tenemos mesa a las 21:00."
        assert reply["last"] is True

    def test_the_concierge_sees_what_the_caller_said(
        self, client, db, voice_restaurant
    ):
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply", return_value="Vale."
            ) as generate,
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg())
                ws.send_json(
                    {"type": "prompt", "voicePrompt": "Mesa para cuatro el viernes"}
                )
                ws.receive_json()

        # generate_reply(db, restaurant, user, conversation, inbound_text, source=)
        assert generate.call_args[0][4] == "Mesa para cuatro el viernes"

    def test_a_booking_from_a_call_is_marked_as_voice(
        self, client, db, voice_restaurant
    ):
        # Without this the CRM cannot tell a call from a chat, which is the
        # whole reason for recording the source.
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply", return_value="Hecho."
            ) as generate,
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg())
                ws.send_json({"type": "prompt", "voicePrompt": "Resérvame"})
                ws.receive_json()

        assert generate.call_args.kwargs.get("source") == "voice"

    def test_the_call_is_recorded(self, client, db, voice_restaurant):
        # Read the id up front: the endpoint closes the session it is handed —
        # its own, in production — which detaches anything loaded before.
        restaurant_id = voice_restaurant.id

        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", return_value="Vale."),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-recorded"))
                ws.send_json({"type": "prompt", "voicePrompt": "Hola"})
                ws.receive_json()

        call = db.query(VoiceCall).filter(VoiceCall.call_sid == "CA-recorded").first()
        assert call is not None
        assert call.restaurant_id == restaurant_id


class TestWhenThingsBreak:
    def test_a_failing_concierge_says_the_fallback_not_nothing(
        self, client, db, voice_restaurant
    ):
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply",
                side_effect=RuntimeError("boom"),
            ),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg())
                ws.send_json({"type": "prompt", "voicePrompt": "Hola"})
                reply = ws.receive_json()

        assert reply["type"] == "text"
        assert "no puedo" in reply["token"].lower()

    def test_a_failed_call_is_recorded_as_an_error(self, client, db, voice_restaurant):
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply",
                side_effect=RuntimeError("boom"),
            ),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-broken"))
                ws.send_json({"type": "prompt", "voicePrompt": "Hola"})
                ws.receive_json()

        call = db.query(VoiceCall).filter(VoiceCall.call_sid == "CA-broken").first()
        assert call.outcome == "error"

    def test_a_call_to_an_unknown_number_is_closed(self, client, db):
        with _session(db):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-x", to="+34600000000"))
                reply = ws.receive_json()

        assert reply["type"] == "end"

    def test_without_the_ai_configured_the_stream_is_closed(
        self, client, db, monkeypatch
    ):
        from app.core.config import settings

        monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
        _wire(db, slug="bar-stream-no-ai", phone="+34647000111")

        with _session(db):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-no-ai", to="+34647000111"))
                reply = ws.receive_json()

        assert reply["type"] == "end"


class TestTheLegalLine:
    def test_no_audio_is_ever_stored(self):
        # Transcript only: the design rules out audio, and the lawful basis it
        # relies on assumes none is kept.
        from pathlib import Path

        source = (
            Path(__file__).resolve().parents[1] / "app" / "routers" / "voice_stream.py"
        )
        text = source.read_text(encoding="utf-8")

        for forbidden in ("RecordingUrl", "recordingUrl", "<Record", "media_payload"):
            assert forbidden not in text


class TestTheCallLeavesATranscript:
    """The first live call left only tool rows.

    `generate_reply` is channel-blind by design and writes neither side of the
    conversation; the chat writes them in `process_inbound_message`, and voice
    had no equivalent. So the call vanished the moment it ended — the shared
    thread could not recall it, and "we keep a transcript, never audio" was not
    true of the transcript either.
    """

    def _talk(self, client, db, written: str, heard: str = "Quiero reservar"):
        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", return_value=written),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-transcript"))
                ws.send_json({"type": "prompt", "voicePrompt": heard})
                return ws.receive_json()

    def _rows(self, db, role: str):
        from app.models.whatsapp import WhatsAppMessage

        return (
            db.query(WhatsAppMessage)
            .filter(WhatsAppMessage.role == role, WhatsAppMessage.channel == "voice")
            .all()
        )

    def test_what_the_caller_said_is_kept(self, client, db, voice_restaurant):
        self._talk(client, db, "Claro.", heard="Mesa para dos el viernes")

        assert [r.content for r in self._rows(db, "customer")] == [
            "Mesa para dos el viernes"
        ]

    def test_what_the_agent_said_is_kept(self, client, db, voice_restaurant):
        self._talk(client, db, "Tenemos mesa a las nueve.")

        assert [r.content for r in self._rows(db, "assistant")] == [
            "Tenemos mesa a las nueve."
        ]

    def test_the_stored_reply_is_what_was_spoken_not_what_was_written(
        self, client, db, voice_restaurant
    ):
        # The same rule the chat follows for the AI disclosure: the row records
        # what reached the guest. They never heard the asterisks.
        self._talk(client, db, "Reserva en **Demo Bistro** 🎉")

        stored = self._rows(db, "assistant")[0].content
        assert stored == "Reserva en Demo Bistro"

    def test_the_rows_are_marked_as_voice(self, client, db, voice_restaurant):
        self._talk(client, db, "Vale.")

        assert len(self._rows(db, "customer")) == 1
        assert len(self._rows(db, "assistant")) == 1


class TestWhatIsSpokenIsClean:
    def test_markdown_never_reaches_the_caller(self, client, db, voice_restaurant):
        with (
            _session(db),
            patch(
                "app.routers.voice_stream.generate_reply",
                return_value="¡Listo! 🎉 Reserva en **Demo Bistro**:\n- 2 personas",
            ),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-clean"))
                ws.send_json({"type": "prompt", "voicePrompt": "Confirmo"})
                reply = ws.receive_json()

        assert "*" not in reply["token"]
        assert "🎉" not in reply["token"]
        assert "- " not in reply["token"]
        assert "Demo Bistro" in reply["token"]


class TestTheOutcomeSaysWhatHappened:
    """The first live call booked a table and was filed as "message"."""

    def _hang_up_after(self, client, db, sid: str, booked: bool):
        def _reply(db_, restaurant, user, conversation, text, source="whatsapp"):
            if booked:
                conversation.reservation_id = "res-xyz"
                db_.flush()
            return "Hecho."

        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", side_effect=_reply),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg(sid))
                ws.send_json({"type": "prompt", "voicePrompt": "Resérvame"})
                ws.receive_json()

        return db.query(VoiceCall).filter(VoiceCall.call_sid == sid).first()

    def test_a_call_that_booked_is_a_reservation(self, client, db, voice_restaurant):
        call = self._hang_up_after(client, db, "CA-booked", booked=True)

        assert call.outcome == "reservation"

    def test_a_call_that_did_not_book_is_a_message(self, client, db, voice_restaurant):
        call = self._hang_up_after(client, db, "CA-nobook", booked=False)

        assert call.outcome == "message"

    def test_hanging_up_waits_until_the_call_is_filed(
        self, client, db, voice_restaurant, monkeypatch
    ):
        # The endpoint files the outcome in its finally block, once it notices
        # the hang-up. Here it notices late without blocking the event loop, as
        # a slow database would make it; the call must still be filed by the
        # time the test reads it. Shielded, so closing the socket cannot cut
        # the delay short.
        real_receive_json = WebSocket.receive_json

        async def notices_the_hang_up_late(websocket, mode="text"):
            try:
                return await real_receive_json(websocket, mode)
            except WebSocketDisconnect:
                with anyio.CancelScope(shield=True):
                    await anyio.sleep(0.2)
                raise

        monkeypatch.setattr(WebSocket, "receive_json", notices_the_hang_up_late)

        call = self._hang_up_after(client, db, "CA-late", booked=True)

        assert call.outcome == "reservation"

    def test_a_caller_who_hangs_up_during_the_greeting_abandoned(
        self, client, db, voice_restaurant
    ):
        with _session(db):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-silent"))

        call = db.query(VoiceCall).filter(VoiceCall.call_sid == "CA-silent").first()
        assert call.outcome == "abandoned"
        assert call.turns == 0


class TestItHangsUpWhenItIsDone:
    """The first live call ended in silence: the agent finished and the line
    stayed open, so the caller had to work out it was over and hang up.

    Saying goodbye and ending in the same breath would cut the goodbye off, so
    the TwiML subscribes to `tokens-played` and the session ends when Twilio
    reports it has finished speaking. The old version guessed from an estimated
    speaking rate, which survives only as the fallback for an event that never
    comes.
    """

    def _finish(self, client, db, goodbye: str, resolve: bool, confirm_played: bool):
        def _reply(db_, restaurant, user, conversation, text, source="whatsapp"):
            if resolve:
                conversation.status = "resolved"
                db_.flush()
            return goodbye

        received = []
        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", side_effect=_reply),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-bye"))
                ws.send_json({"type": "prompt", "voicePrompt": "Gracias, adiós"})
                received.append(ws.receive_json())
                if resolve:
                    if confirm_played:
                        ws.send_json({"type": "info", "name": "tokensPlayed"})
                    received.append(ws.receive_json())
        return received

    def test_it_says_goodbye_before_hanging_up(self, client, db, voice_restaurant):
        received = self._finish(
            client, db, "Perfecto, hasta mañana.", resolve=True, confirm_played=True
        )

        assert received[0]["token"] == "Perfecto, hasta mañana."
        assert received[1]["type"] == "end"

    def test_it_hangs_up_as_soon_as_twilio_says_it_finished_speaking(
        self, client, db, voice_restaurant
    ):
        import time

        started = time.monotonic()
        self._finish(client, db, "Adiós." * 40, resolve=True, confirm_played=True)

        # The fallback for a goodbye this long is seconds away; the event is not.
        assert time.monotonic() - started < 2

    def test_it_still_hangs_up_if_twilio_never_reports(
        self, client, db, voice_restaurant
    ):
        # The caller has been told goodbye. Waiting forever on an event that
        # does not come would hold the line open.
        received = self._finish(
            client, db, "Adiós.", resolve=True, confirm_played=False
        )

        assert received[1]["type"] == "end"

    def test_it_does_not_hang_up_mid_conversation(self, client, db, voice_restaurant):
        received = self._finish(
            client, db, "¿Para cuántas personas?", resolve=False, confirm_played=False
        )

        assert received[0]["token"] == "¿Para cuántas personas?"
        assert len(received) == 1

    def test_a_longer_goodbye_gets_a_longer_safety_net(self):
        from app.routers.voice_stream import _hangup_delay

        assert _hangup_delay("Adiós.") < _hangup_delay("Adiós. " * 20)

    def test_the_safety_net_is_bounded(self):
        from app.routers.voice_stream import MAX_HANGUP_WAIT_SECONDS, _hangup_delay

        assert _hangup_delay("x" * 10000) == MAX_HANGUP_WAIT_SECONDS


class TestItFollowsTheCallerIfTheyChangeMidCall:
    """The session already starts in the caller's language, chosen from the
    keypad, so the first turn only tells this side where the call began.

    A change AFTER that is a real change — someone who picked Spanish and then
    switched to English — and is passed on to Twilio.
    """

    def _two_turns(self, client, db, first: str, second: str, sid: str):
        sent = []
        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", return_value="Vale."),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg(sid))
                ws.send_json({"type": "prompt", "voicePrompt": "Hola", "lang": first})
                sent.append(ws.receive_json())
                ws.send_json({"type": "prompt", "voicePrompt": "Hello", "lang": second})
                for _ in range(3):
                    m = ws.receive_json()
                    sent.append(m)
                    if m.get("type") == "text":
                        break
        return sent

    def test_the_first_turn_only_establishes_where_we_started(
        self, client, db, voice_restaurant
    ):
        sent = self._two_turns(client, db, "en-US", "en-US", "CA-start-en")

        assert not any(m.get("type") == "language" for m in sent)

    def test_a_change_mid_call_is_passed_on(self, client, db, voice_restaurant):
        sent = self._two_turns(client, db, "es-ES", "en-US", "CA-mid-change")

        switch = next(m for m in sent if m.get("type") == "language")
        assert switch["ttsLanguage"] == "en-US"
        assert switch["transcriptionLanguage"] == "en-US"

    def test_staying_in_one_language_switches_nothing(
        self, client, db, voice_restaurant
    ):
        sent = self._two_turns(client, db, "es-ES", "es-ES", "CA-no-change")

        assert not any(m.get("type") == "language" for m in sent)

    def test_a_language_we_do_not_support_is_ignored(
        self, client, db, voice_restaurant
    ):
        # Better to carry on than to ask Twilio for a language it does not have
        # and lose the call outright.
        sent = self._two_turns(client, db, "es-ES", "xx-XX", "CA-bad-lang")

        assert not any(m.get("type") == "language" for m in sent)


class TestTheModelsOwnLanguageSwitchWins:
    """A live call where the customer switched language mid-call.

    The customer said "English" and the agent answered in English — it has
    always been able to. But Twilio kept reporting `lang: es-ES`, because its
    ears were set to Spanish and it can only report what it heard. No switch
    was sent, so a Spanish voice read the English aloud. Twilio's detection is
    a hint; the model read the actual words, so the model is asked.
    """

    def _speak(self, client, db, declares: str | None, sid: str, detected="es-ES"):
        def _reply(db_, restaurant, user, conversation, text, source="whatsapp"):
            if declares:
                conversation.language = declares
                db_.flush()
            return "Of course."

        sent = []
        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", side_effect=_reply),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg(sid))
                ws.send_json(
                    {
                        "type": "prompt",
                        "voicePrompt": "English",
                        "lang": detected,
                    }
                )
                for _ in range(4):
                    m = ws.receive_json()
                    sent.append(m)
                    if m.get("type") in ("text", "end"):
                        break
        return sent

    def test_the_model_can_switch_when_twilio_did_not_notice(
        self, client, db, voice_restaurant
    ):
        sent = self._speak(client, db, declares="en-US", sid="CA-model-lang")

        switch = next(m for m in sent if m.get("type") == "language")
        assert switch["ttsLanguage"] == "en-US"
        assert switch["transcriptionLanguage"] == "en-US"

    def test_the_switch_happens_before_the_english_is_spoken(
        self, client, db, voice_restaurant
    ):
        # The whole point: switching afterwards is the Spanish accent again.
        sent = self._speak(client, db, declares="en-US", sid="CA-model-order")

        kinds = [m.get("type") for m in sent]
        assert kinds.index("language") < kinds.index("text")

    def test_no_switch_when_the_model_asks_for_nothing(
        self, client, db, voice_restaurant
    ):
        sent = self._speak(client, db, declares=None, sid="CA-model-none")

        assert not any(m.get("type") == "language" for m in sent)

    def test_a_language_we_do_not_support_is_ignored(
        self, client, db, voice_restaurant
    ):
        sent = self._speak(client, db, declares="xx-XX", sid="CA-model-bad")

        assert not any(m.get("type") == "language" for m in sent)


class TestTheVoiceFollowsTheLanguage:
    def test_no_single_voice_is_pinned_in_the_twiml(self, client, db):
        # Pinning es-ES-Neural2-A for every call is exactly what read English in
        # a Spanish accent. A voice may be named, but only per
        # language, from `settings.relay_voices` (Option A of the voice gate);
        # a language without one still gets Twilio's default for that language.
        import inspect

        from app.routers.webhooks_voice import _relay

        source = inspect.getsource(_relay)

        assert "settings.relay_voices.get(language)" in source
        assert "Neural2" not in source
        assert "Polly." not in source and "Google." not in source


class TestItIsToldToHangUp:
    def test_the_prompt_says_to_call_end_call(self):
        # The agent said goodbye and left the line open, because the prompt
        # asked for a goodbye and never mentioned the tool.
        from app.services.concierge_service import VOICE_STYLE

        assert "end_call" in VOICE_STYLE

    def test_the_prompt_says_to_switch_before_replying(self):
        from app.services.concierge_service import VOICE_STYLE

        assert "switch_language" in VOICE_STYLE


class TestItKeepsTheCallersLanguage:
    """Calls in English went back to Spanish at the confirmation.

    The voice rules told the model to "write plain spoken Spanish" and gave the
    confirmation as a Spanish example ("¿Lo confirmo?"). Through small talk the
    caller's language won; at the one turn the example describes, the example
    did, and the summary came out in Spanish.
    """

    def test_the_voice_rules_never_ask_for_spanish(self):
        from app.services.concierge_service import VOICE_STYLE

        assert "Spanish" not in VOICE_STYLE

    def test_no_example_is_written_in_spanish(self):
        from app.services.concierge_service import VOICE_STYLE

        for spanish in ("¿Lo confirmo?", "mesa para", "a las diez"):
            assert spanish not in VOICE_STYLE

    def test_it_is_told_to_keep_the_language_through_the_confirmation(self):
        from app.services.concierge_service import VOICE_STYLE

        rule = VOICE_STYLE.lower()
        assert "language of the call" in rule
        assert "confirm" in rule.split("language of the call", 1)[1].split("\n- ", 1)[0]


class TestTheToolsOnACall:
    def test_both_tools_are_offered_on_a_call_and_never_in_chat(self):
        from app.services.concierge_tools import tools_for

        voice = {t["name"] for t in tools_for("voice")}
        chat = {t["name"] for t in tools_for("whatsapp")}

        assert {"end_call", "switch_language"} <= voice
        assert not {"end_call", "switch_language"} & chat


class TestEveryTurnNamesTheLanguageItIsIn:
    """Twilio speaks a turn in the session language when the turn does not name
    one, so naming it is belt and braces — but only once the value is right.

    An earlier version defaulted it to "es-ES", which was harmless while every
    session started in Spanish and wrong the moment one could start in English.
    The value is now learned from the first turn Twilio reports.
    """

    def _turn(self, client, db, started_in: str, switches_to: str | None, sid: str):
        def _reply(db_, restaurant, user, conversation, text, source="whatsapp"):
            if switches_to:
                conversation.language = switches_to
                db_.flush()
            return "Vale."

        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", side_effect=_reply),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg(sid))
                ws.send_json(
                    {"type": "prompt", "voicePrompt": "Hola", "lang": started_in}
                )
                for _ in range(3):
                    m = ws.receive_json()
                    if m.get("type") == "text":
                        return m
        raise AssertionError("no spoken turn")

    def test_a_spanish_session_names_spanish(self, client, db, voice_restaurant):
        assert self._turn(client, db, "es-ES", None, "CA-tag-es")["lang"] == "es-ES"

    def test_an_english_session_names_english_not_spanish(
        self, client, db, voice_restaurant
    ):
        # The defect the learned value prevents.
        assert self._turn(client, db, "en-US", None, "CA-tag-en")["lang"] == "en-US"

    def test_a_switch_mid_turn_is_named(self, client, db, voice_restaurant):
        assert self._turn(client, db, "es-ES", "fr-FR", "CA-tag-fr")["lang"] == "fr-FR"


class TestAnEarlierCallDoesNotChooseTheLanguage:
    """A call in English answered its first real question in Spanish.

    The conversation is shared by every call and chat from the same number, and
    `conversation.language` outlived the call that set it. A caller whose last
    call ended in Spanish pressed one for English, heard the English greeting
    — fixed in the TwiML — and then, after the agent's first reply, the stream
    read the stored "es-ES", took it for a switch the model had just asked for,
    and moved the call to Spanish.
    """

    def _first_turn(self, client, db, restaurant, stored: str, started_in: str):
        from app.services.concierge_service import (
            find_or_create_user,
            get_or_create_conversation,
        )

        caller = _setup_msg()["from"]
        earlier = get_or_create_conversation(
            db, restaurant.id, caller, find_or_create_user(db, caller)
        )
        earlier.language = stored
        db.commit()

        sent = []
        with (
            _session(db),
            patch("app.routers.voice_stream.generate_reply", return_value="Sure."),
        ):
            with client.websocket_connect("/webhooks/voice/stream") as ws:
                ws.send_json(_setup_msg("CA-stale-lang"))
                ws.send_json(
                    {
                        "type": "prompt",
                        "voicePrompt": "I'd like a table",
                        "lang": started_in,
                    }
                )
                for _ in range(3):
                    m = ws.receive_json()
                    sent.append(m)
                    if m.get("type") == "text":
                        break
        return sent

    def test_a_stored_spanish_does_not_turn_an_english_call_spanish(
        self, client, db, voice_restaurant
    ):
        sent = self._first_turn(client, db, voice_restaurant, "es-ES", "en-US")

        assert not [m for m in sent if m.get("type") == "language"]
        assert sent[-1]["lang"] == "en-US"

    def test_the_call_records_its_own_language(self, client, db, voice_restaurant):
        from app.models.whatsapp import WhatsAppConversation

        self._first_turn(client, db, voice_restaurant, "es-ES", "en-US")

        conversation = db.query(WhatsAppConversation).first()
        assert conversation.language == "en-US"
