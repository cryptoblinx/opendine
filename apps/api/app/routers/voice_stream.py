"""The ConversationRelay WebSocket.

Twilio does the listening and the speaking; this handles text, one finished
utterance at a time. That is the whole reason the chat's concierge is reused
instead of rebuilt — see `generate_reply`.

Transcript only. Nothing here touches audio.
"""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.database import SessionLocal
from app.core.features import ai_configured
from app.core.twilio_signature import validate_twilio_websocket
from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber
from app.services.concierge_service import (
    find_or_create_user,
    generate_reply,
    get_or_create_conversation,
)
from app.models.whatsapp import WhatsAppMessage
from app.routers.webhooks_voice import stream_url
from app.services.voice_call_service import finish_call, start_call
from app.services.voice_summary import send_call_summary
from app.services.voice_text import for_speech

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/voice", tags=["webhooks"])

FALLBACK_PHRASE = (
    "Disculpe, ahora no puedo ayudarle. Le escribimos por WhatsApp enseguida."
)

# Characters of synthesised speech per second, used as a safety-net timeout when
# waiting out the goodbye before hanging up. Raise it if a goodbye is ever
# clipped.
SPEECH_RATE_CPS = 14.0
HANGUP_MARGIN_SECONDS = 1.2
MAX_HANGUP_WAIT_SECONDS = 15.0

# The languages the agent will switch to when it hears one. Twilio reports the
# detected language on every prompt, but it only hears what the transcription
# language lets it hear: until the first switch those ears are in the session
# language, so a caller speaking a language that shares the alphabet is
# recognised and one writing in another script may not be.
SUPPORTED_LANGUAGES = {
    "es-ES",
    "en-US",
    "en-GB",
    "fr-FR",
    "de-DE",
    "it-IT",
    "pt-PT",
    "pt-BR",
    "gl-ES",
    "eu-ES",
    "nl-NL",
    "ru-RU",
    "zh-CN",
    "ja-JP",
    "ar-XA",
}
DEFAULT_LANGUAGE = "es-ES"


async def _hang_up(websocket: WebSocket) -> None:
    await websocket.send_json(
        {
            "type": "end",
            "handoffData": json.dumps(
                {"reasonCode": "completed", "reason": "The agent ended the call"}
            ),
        }
    )


async def _wait_until_spoken(websocket: WebSocket, said: str) -> None:
    """Block until Twilio reports the goodbye played, or until it must have.

    `events="tokens-played"` makes Twilio say when it has finished speaking, so
    the goodbye is never cut off. The timeout exists because hanging on an
    event that never comes would hold the line open indefinitely — and the
    caller has already been told goodbye.
    """
    try:
        await asyncio.wait_for(
            _await_tokens_played(websocket), timeout=_hangup_delay(said)
        )
    except (asyncio.TimeoutError, WebSocketDisconnect, RuntimeError, ValueError):
        return


async def _await_tokens_played(websocket: WebSocket) -> None:
    while True:
        message = await websocket.receive_json()
        if message.get("type") in ("info", "tokensPlayed", "tokens-played"):
            return
        # A caller who starts talking again during the goodbye has something to
        # say; stop waiting and let the session end rather than ignore them.
        if message.get("type") == "prompt":
            return


async def _switch_language(websocket: WebSocket, code: str) -> None:
    """Tell Twilio to listen and speak in this language for the rest of the call."""
    await websocket.send_json(
        {
            "type": "language",
            "ttsLanguage": code,
            "transcriptionLanguage": code,
        }
    )


def _hangup_delay(text: str) -> float:
    """The longest it could possibly take to say this, as a safety net."""
    return min(
        len(text) / SPEECH_RATE_CPS + HANGUP_MARGIN_SECONDS, MAX_HANGUP_WAIT_SECONDS
    )


def _say(text: str, language: str | None = None, last: bool = True) -> dict:
    """A turn for Twilio to speak.

    `lang` is sent only once the agent has switched language mid-call. The
    session is now started in the caller's language — chosen from the keypad
    before the agent takes over — and Twilio applies that session language
    whenever a turn does not name one. Naming it unconditionally would have
    stamped every turn with the default language, including the calls that
    start in English.
    """
    message = {"type": "text", "token": text, "last": last}
    if language:
        message["lang"] = language
    return message


@router.websocket("/stream")
async def voice_stream(websocket: WebSocket) -> None:
    # Only Twilio may open this socket. The setup message names the restaurant
    # and the caller, and both are believed from then on, so anyone else who
    # could open it would become whichever diner they claimed, bookings and
    # all. Refused before accepting: the upgrade is answered with 403 and
    # nothing below runs.
    signature = websocket.headers.get("X-Twilio-Signature", "")
    expected_url = stream_url()
    if not validate_twilio_websocket(signature, expected_url):
        # Never the signature itself: it is the same on every call, so a
        # logged one could be replayed.
        logger.warning(
            "Refused a voice stream handshake with %s, checked against %s",
            "an invalid Twilio signature" if signature else "no Twilio signature",
            expected_url,
        )
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()

    db = SessionLocal()
    call = None
    restaurant = None
    user = None
    conversation = None
    turns = 0
    language: str | None = None
    try:
        while True:
            try:
                message = await websocket.receive_json()
            except (WebSocketDisconnect, RuntimeError, ValueError):
                # The caller hung up, or Twilio sent something that is not JSON.
                break

            kind = message.get("type")

            if kind == "setup":
                called = str(message.get("to") or "").replace("whatsapp:", "")
                number = (
                    db.query(WhatsAppNumber)
                    .filter(
                        WhatsAppNumber.phone_number == called,
                        WhatsAppNumber.is_active.is_(True),
                    )
                    .first()
                )
                restaurant = (
                    db.query(Restaurant)
                    .filter(Restaurant.id == number.restaurant_id)
                    .first()
                    if number
                    else None
                )
                if not restaurant or not ai_configured():
                    # The TwiML never reaches ConversationRelay in this case, so
                    # this is belt and braces: a stale session must not get a
                    # concierge when the AI is not configured.
                    await websocket.send_json({"type": "end"})
                    break

                caller = str(message.get("from") or "").replace("whatsapp:", "")
                user = find_or_create_user(db, caller)
                conversation = get_or_create_conversation(
                    db, restaurant.id, caller, user
                )
                call = start_call(
                    db, restaurant, conversation, str(message.get("callSid") or "")
                )
                continue

            if kind == "prompt":
                if call is None:
                    # A prompt before setup: nothing is known about the caller.
                    await websocket.send_json({"type": "end"})
                    break

                heard = str(message.get("voicePrompt") or "")
                turns += 1

                # Twilio reports the language it heard, which is the language
                # the session was started in — the caller picked it from the
                # keypad before the agent took over. The first prompt is
                # therefore how this side learns where the call started; no
                # switch is needed for it.
                detected = str(message.get("lang") or "")
                if language is None:
                    language = detected or DEFAULT_LANGUAGE
                    # The conversation is shared by every call and chat from
                    # this number, so its stored language is whatever the LAST
                    # one ended in. Left alone, a Spanish call yesterday would
                    # turn today's English call Spanish after the first reply:
                    # the check below would take the stale value for a switch
                    # the model just asked for. This call's own language takes
                    # over.
                    conversation.language = language
                    db.flush()
                elif (
                    detected
                    and detected != language
                    and detected in SUPPORTED_LANGUAGES
                ):
                    # It only hears what its transcription language lets it
                    # hear, so this is a hint and never the last word — the
                    # model's own switch_language below is the reliable signal.
                    language = detected
                    await _switch_language(websocket, language)

                # The call leaves a transcript, exactly as the chat does.
                # generate_reply is channel-blind by design and writes neither
                # side — the chat writes them in process_inbound_message, so
                # voice writes them here. Without this the call vanishes the
                # moment it ends: the chat cannot recall what was said on the
                # phone, and "we keep a transcript, never audio" would not be
                # true.
                db.add(
                    WhatsAppMessage(
                        conversation_id=conversation.id,
                        role="customer",
                        content=heard,
                        channel="voice",
                    )
                )
                db.flush()

                try:
                    written = generate_reply(
                        db, restaurant, user, conversation, heard, source="voice"
                    )
                except Exception:
                    logger.exception("Concierge failed mid-call %s", call.call_sid)
                    await websocket.send_json(_say(FALLBACK_PHRASE, language))
                    call.turns = turns
                    finish_call(db, call, "error")
                    call = None
                    break

                # The model's own call to switch_language is the reliable
                # signal: it read the words, Twilio only guessed at the sounds.
                # Applied before the reply is spoken, or the first sentence in
                # the new language comes out in the old language's accent.
                asked_for = (conversation.language or "")[:5]
                if (
                    asked_for
                    and asked_for != language
                    and asked_for in SUPPORTED_LANGUAGES
                ):
                    language = asked_for
                    await _switch_language(websocket, language)

                # What is stored is what the caller heard, not what the model
                # wrote — the same rule the chat follows for the AI disclosure.
                said = for_speech(written)
                db.add(
                    WhatsAppMessage(
                        conversation_id=conversation.id,
                        role="assistant",
                        content=said,
                        channel="voice",
                    )
                )
                db.commit()

                await websocket.send_json(_say(said, language))

                # The agent called end_call, so it has just said goodbye and
                # there is nothing left to do. Without this the line simply
                # goes quiet and the caller has to work out that it is over.
                if conversation.status == "resolved":
                    # Wait for Twilio to finish saying it. The TwiML subscribes
                    # to tokens-played for exactly this; the timeout is the
                    # fallback for when that event never arrives.
                    await _wait_until_spoken(websocket, said)
                    await _hang_up(websocket)
                    break
                continue

            if kind == "interrupt":
                # The caller spoke over the agent. Twilio has already stopped
                # the audio; there is nothing to undo on our side.
                continue

            logger.info("Unhandled ConversationRelay message type %s", kind)
    finally:
        if call is not None and call.ended_at is None:
            call.turns = turns
            # Whether anything was booked decides the outcome:
            # create_reservation sets conversation.reservation_id, so that is
            # the thing to ask.
            if turns == 0:
                outcome = "abandoned"  # hung up during the greeting
            elif conversation is not None and conversation.reservation_id:
                outcome = "reservation"
            else:
                outcome = "message"
            finish_call(db, call, outcome)
            if conversation is not None:
                send_call_summary(db, call, conversation.customer_phone)
        db.close()
