"""TwiML for inbound calls on the restaurant's WhatsApp number.

The smoke endpoint exists to answer one question our code cannot: will Meta and
Twilio actually deliver a WhatsApp call to us? It says a fixed phrase and
nothing else — no database, no Claude, no state — so when it works, the call
path works, and when the real agent breaks later it tells us which side is at
fault.
"""

from __future__ import annotations

import logging

from urllib.parse import urlparse
from xml.sax.saxutils import quoteattr, escape

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.features import ai_configured
from app.core.twilio_signature import validate_twilio_signature
from app.deps import DbSession
from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber
from app.services.voice_call_service import MONTHLY_CALL_CAP, is_capped

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks/voice", tags=["webhooks"])

# Spoken to whoever calls the live number, so Art. 50 applies here too: it says
# it is a machine even though it is only a test.
SMOKE_PHRASE = (
    f"Hola. Le habla un asistente de inteligencia artificial de {settings.APP_NAME}. "
    "Esto es una prueba: si oye este mensaje, las llamadas funcionan. Gracias."
)

TWIML_CONTENT_TYPE = "application/xml"


def _twiml(body: str) -> Response:
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?>\n<Response>{body}</Response>',
        media_type=TWIML_CONTENT_TYPE,
    )


@router.post("/smoke")
async def voice_smoke(request: Request) -> Response:
    """Say one fixed phrase and hang up."""
    body = await request.body()
    if not validate_twilio_signature(request, body):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature"
        )

    logger.info("Voice smoke test answered a call")
    return _twiml(_say(SMOKE_PHRASE, "es-ES"))


# Said before anything else, on every call. Art. 50 weighs more by voice than in
# writing, because the voice sounds human. The lawful basis for the transcript
# is performance of the contract, NOT consent: "staying on the line means you
# agree" does not hold, since a caller who wants a table has no real
# alternative.
VOICE_OPENING = (
    "Hola, ha llamado a {restaurant}. Le atiende un asistente de inteligencia "
    "artificial, no una persona. La llamada se transcribe para gestionar su "
    "reserva, y puede consultar o borrar sus datos cuando quiera. "
    "¿En qué puedo ayudarle?"
)

# Said before the language menu, so the disclosure is still the first thing
# anyone hears — Art. 50 is about the caller knowing, not about where in our
# code the sentence lives.
VOICE_DISCLOSURE = (
    "Hola, ha llamado a {restaurant}. Le atiende un asistente de inteligencia "
    "artificial, no una persona. La llamada se transcribe para gestionar su "
    "reserva, y puede consultar o borrar sus datos cuando quiera."
)

# One sentence, not a seven-language menu: most callers speak the default
# language, and reading them all a list would cost every one of them twenty
# seconds. Whoever says nothing is in the default language in three.
#
# Two sentences, two voices: the English half is said by an English voice. Read
# by the Spanish voice, "press one" came out in a Spanish accent.
LANGUAGE_OFFER_PARTS = (
    ("es-ES", "Para otro idioma, pulse uno."),
    ("en-US", "For another language, press one."),
)
LANGUAGE_OFFER = " " + " ".join(sentence for _, sentence in LANGUAGE_OFFER_PARTS)

# Digits, not speech. Twilio charges per speech recognition — more than all the
# synthesised speech in a whole call — and a single keypress cannot be
# misheard.
#
# Each option in its own language AND its own voice: one Spanish voice reading
# French, German and Russian is what made the menu sound like a machine.
LANGUAGE_MENU_PARTS = (
    ("en-US", "For English, press one."),
    ("fr-FR", "Pour le français, appuyez sur deux."),
    ("de-DE", "Für Deutsch, drücken Sie drei."),
    ("it-IT", "Per l'italiano, prema quattro."),
    ("nl-NL", "Voor Nederlands, druk op vijf."),
    ("ru-RU", "Для русского нажмите шесть."),
    ("es-ES", "O espere para continuar en español."),
)
LANGUAGE_MENU = " ".join(sentence for _, sentence in LANGUAGE_MENU_PARTS)

LANGUAGE_BY_DIGIT = {
    "1": "en-US",
    "2": "fr-FR",
    "3": "de-DE",
    "4": "it-IT",
    "5": "nl-NL",
    "6": "ru-RU",
}

# What the agent says first once the language is settled. The disclosure has
# already been given by then.
RELAY_GREETING = {
    "es-ES": "¿En qué puedo ayudarle?",
    "en-US": "How can I help you?",
    "fr-FR": "Comment puis-je vous aider ?",
    "de-DE": "Wie kann ich Ihnen helfen?",
    "it-IT": "Come posso aiutarla?",
    "nl-NL": "Hoe kan ik u helpen?",
    "ru-RU": "Чем я могу вам помочь?",
}

NO_AGENT_PHRASE = (
    "Thank you for calling. This number does not take bookings by phone. "
    "You can book on the restaurant's website."
)

UNKNOWN_NUMBER_PHRASE = (
    "Gracias por llamar. Este número no está disponible en este momento."
)

# Past the restaurant's monthly cap the caller hears this instead of the agent,
# in the language they picked: every ConversationRelay minute is billed, so an
# agent that only took a message would still cost money on every call past the
# cap. The written concierge on the same number is not capped.
CAPPED_PHRASE = {
    "es-ES": (
        "Gracias por llamar. En este momento no podemos atenderle por teléfono. "
        "Escríbanos por WhatsApp a este mismo número y le atendemos enseguida."
    ),
    "en-US": (
        "Thank you for calling. We can't take your call right now. "
        "Message us on WhatsApp at this same number and we'll answer right away."
    ),
    "fr-FR": (
        "Merci de votre appel. Nous ne pouvons pas vous répondre par téléphone "
        "pour le moment. Écrivez-nous sur WhatsApp au même numéro et nous vous "
        "répondrons tout de suite."
    ),
    "de-DE": (
        "Vielen Dank für Ihren Anruf. Wir können Ihren Anruf gerade nicht "
        "annehmen. Schreiben Sie uns auf WhatsApp unter derselben Nummer, dann "
        "antworten wir sofort."
    ),
    "it-IT": (
        "Grazie per aver chiamato. Al momento non possiamo rispondere al telefono. "
        "Ci scriva su WhatsApp a questo stesso numero e le risponderemo subito."
    ),
    "nl-NL": (
        "Bedankt voor uw telefoontje. We kunnen u nu niet te woord staan. Stuur "
        "ons een bericht via WhatsApp naar hetzelfde nummer en we antwoorden meteen."
    ),
    "ru-RU": (
        "Спасибо за звонок. Сейчас мы не можем ответить по телефону. Напишите нам "
        "в WhatsApp на этот же номер, и мы сразу ответим."
    ),
}

# Named, unlike the agent's relay: no basic voice speaks Dutch or Russian, and
# a voice that cannot speak the language fails the <Say> — silence, then a
# hang-up, on the one path meant to be heard. Amazon Polly standard voices.
CAPPED_VOICE = {
    "es-ES": "Polly.Lucia",
    "en-US": "Polly.Joanna",
    "fr-FR": "Polly.Celine",
    "de-DE": "Polly.Marlene",
    "it-IT": "Polly.Carla",
    "nl-NL": "Polly.Lotte",
    "ru-RU": "Polly.Tatyana",
}

# Not pinned to ONE voice. Twilio picks the default voice for the CURRENT
# language when `voice` is absent, and pinning the relay to a Spanish voice
# makes the agent read English in a Spanish accent: the language switches and
# the mouth does not. A voice can be pinned PER LANGUAGE through
# `settings.relay_voices`: the call is settled in one language before the first
# word, so a per-language voice cannot reproduce that problem, and a language
# without a configured voice still gets Twilio's default.
#
# ElevenLabs, for a voice that sounds like a person rather than a machine.
# Twilio has a default ElevenLabs voice for every language on the menu, so the
# rule above still holds: no voice is named.
TTS_PROVIDER = "ElevenLabs"

# No Catalan by voice: Twilio could not transcribe it with Deepgram or Google.
# Catalan is still answered in writing.

DEFAULT_LANGUAGE = "es-ES"

# Deepgram, not Google. Twilio's own default for new accounts is Deepgram, and
# pinning to Google made the caller's sentences arrive chopped, so the agent
# had to ask twice. Deepgram's default model here is nova-3-general.
TRANSCRIPTION_PROVIDER = "Deepgram"

# How long a silence ends the caller's turn, in milliseconds (600-5000). The
# default is "auto", which cut people off mid-sentence; a second of quiet is a
# pause for thought on the phone, not the end of a sentence.
SPEECH_TIMEOUT_MS = 1200

# "uh-huh", "okay", "mm-hm" are someone listening, not someone interrupting.
IGNORE_BACKCHANNEL = "true"

# tokens-played tells us when Twilio has FINISHED speaking. Without it the
# hang-up after a goodbye had to be guessed from an estimated speaking rate.
RELAY_EVENTS = "tokens-played"


def stream_url() -> str:
    """The wss:// URL ConversationRelay connects back to.

    Also the URL Twilio signs that connection over, so the stream checks the
    handshake against this and nothing else: the two cannot drift apart.
    """
    host = urlparse(settings.API_URL).netloc
    return f"wss://{host}/webhooks/voice/stream"


def _resolve(db, called: str):
    """The restaurant behind the number called, if it may use the agent."""
    number = (
        db.query(WhatsAppNumber)
        .filter(
            WhatsAppNumber.phone_number == called,
            WhatsAppNumber.is_active.is_(True),
        )
        .first()
    )
    if not number:
        return None
    restaurant = (
        db.query(Restaurant).filter(Restaurant.id == number.restaurant_id).first()
    )
    return restaurant if restaurant and ai_configured() else None


def _called_number(form) -> str:
    return str(form.get("To") or "").replace("whatsapp:", "")


async def _twilio_form(request: Request):
    """The posted form, once the signature checks out."""
    body = await request.body()
    if not validate_twilio_signature(request, body):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid Twilio signature"
        )
    return await request.form()


def _say_voice(language: str) -> str | None:
    """The voice for a <Say> in `language`.

    The relay's ElevenLabs voice for that language when one is configured
    (`settings.relay_voices`), so the opening and the agent are the same voice.
    Otherwise Spanish keeps the account's default voice (set in the Twilio
    console) and every other language gets its named Polly voice: a <Say> in a
    language its voice cannot speak is silence and then a hang-up.
    """
    relay_voice = settings.relay_voices.get(language)
    if relay_voice:
        return f"ElevenLabs.{relay_voice.split('-', 1)[0]}"
    if language == DEFAULT_LANGUAGE:
        return None
    return CAPPED_VOICE.get(language)


def _say(text: str, language: str) -> str:
    voice = _say_voice(language)
    voice_attr = f" voice={quoteattr(voice)}" if voice else ""
    return f"<Say language={quoteattr(language)}{voice_attr}>{escape(text)}</Say>"


def _relay(restaurant, language: str) -> Response:
    """Hand the call to ConversationRelay, settled in one language.

    The language is fixed here rather than switched mid-session, because
    switching does not reliably move the voice: calls ran in English through a
    Spanish voice, with the session switch acknowledged and every turn tagged.
    Set before the first word, it is the one thing Twilio honours.
    """
    greeting = RELAY_GREETING.get(language, RELAY_GREETING["es-ES"])
    voice = settings.relay_voices.get(language)
    voice_attr = f"voice={quoteattr(voice)} " if voice else ""

    # quoteattr, not an f-string: the greeting and the restaurant's own name can
    # carry an apostrophe, which would otherwise break the XML.
    return _twiml(
        "<Connect>"
        f"<ConversationRelay url={quoteattr(stream_url())} "
        f"welcomeGreeting={quoteattr(greeting)} "
        f"language={quoteattr(language)} "
        f"ttsProvider={quoteattr(TTS_PROVIDER)} "
        f"{voice_attr}"
        f"transcriptionProvider={quoteattr(TRANSCRIPTION_PROVIDER)} "
        f"speechTimeout={quoteattr(str(SPEECH_TIMEOUT_MS))} "
        f"ignoreBackchannel={quoteattr(IGNORE_BACKCHANNEL)} "
        f"events={quoteattr(RELAY_EVENTS)} "
        "/>"
        "</Connect>"
    )


@router.post("/incoming")
async def voice_incoming(request: Request, db: DbSession) -> Response:
    """Say who is speaking, then offer another language in one sentence."""
    form = await _twilio_form(request)
    called = _called_number(form)

    restaurant = _resolve(db, called)
    if restaurant is None:
        logger.warning("Voice call to an unknown or unlicensed number %s", called)
        return _twiml(_say(NO_AGENT_PHRASE, "en-US"))

    disclosure = VOICE_DISCLOSURE.format(restaurant=restaurant.name)
    spanish_offer, *other_offers = LANGUAGE_OFFER_PARTS
    said = _say(f"{disclosure} {spanish_offer[1]}", spanish_offer[0]) + "".join(
        _say(sentence, language) for language, sentence in other_offers
    )
    # Three seconds: long enough to reach for the keypad, short enough that a
    # default-language speaker barely notices it happened.
    return _twiml(
        '<Gather numDigits="1" timeout="3" action="/webhooks/voice/language" method="POST">'
        f"{said}"
        "</Gather>"
        '<Redirect method="POST">/webhooks/voice/connect</Redirect>'
    )


@router.post("/language")
async def voice_language(request: Request, db: DbSession) -> Response:
    """Read the menu, but only to someone who asked for it."""
    form = await _twilio_form(request)
    if str(form.get("Digits") or "") != "1":
        # Said nothing, or pressed something else: the default language, without comment.
        return _twiml('<Redirect method="POST">/webhooks/voice/connect</Redirect>')

    return _twiml(
        '<Gather numDigits="1" timeout="5" action="/webhooks/voice/connect" method="POST">'
        + "".join(
            _say(sentence, language) for language, sentence in LANGUAGE_MENU_PARTS
        )
        + "</Gather>"
        '<Redirect method="POST">/webhooks/voice/connect</Redirect>'
    )


@router.post("/connect")
async def voice_connect(request: Request, db: DbSession) -> Response:
    """Start the agent in the language the caller settled on."""
    form = await _twilio_form(request)
    called = _called_number(form)

    restaurant = _resolve(db, called)
    if restaurant is None:
        return _twiml(_say(NO_AGENT_PHRASE, "en-US"))

    language = LANGUAGE_BY_DIGIT.get(str(form.get("Digits") or ""), DEFAULT_LANGUAGE)

    if is_capped(db, restaurant.id):
        logger.warning(
            "Restaurant %s is past the %s-call cap; sending the caller to WhatsApp",
            restaurant.id,
            MONTHLY_CALL_CAP,
        )
        if language not in CAPPED_PHRASE:
            language = DEFAULT_LANGUAGE
        return _twiml(
            f"<Say voice={quoteattr(CAPPED_VOICE[language])} "
            f"language={quoteattr(language)}>{escape(CAPPED_PHRASE[language])}</Say>"
        )

    return _relay(restaurant, language)
