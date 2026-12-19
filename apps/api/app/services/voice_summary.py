"""The WhatsApp message that follows a call.

Nobody remembers a phone call, and the caller has no record of what the machine
said it would do. Sent only when there is something to report — a notification
about nothing is spam — and it never promises a call back, because nothing in
this system makes one.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

from app.models.reservation import Reservation
from app.models.voice_call import VoiceCall
from app.models.whatsapp import WhatsAppMessage
from app.services.whatsapp_service import _send

logger = logging.getLogger(__name__)

# Outcomes worth writing about. "abandoned" is deliberately absent: the caller
# hung up during the greeting and has nothing to be reminded of.
REPORTABLE = ("reservation", "message", "handoff", "error")

DEFAULT_LANGUAGE = "en"

_MESSAGE_BODY = {
    "en": (
        "Thank you for calling. We have noted your request and the restaurant "
        "has it now. If you prefer, you can continue here in writing."
    ),
    "es": (
        "Gracias por su llamada. Hemos tomado nota de su solicitud y el restaurante "
        "la tiene ya. Si prefiere, puede seguir por aquí por escrito."
    ),
}

_ERROR_BODY = {
    "en": (
        "Sorry, the call was cut off before we could help you. "
        "If you write to us here we will answer right away."
    ),
    "es": (
        "Disculpe, se ha cortado la llamada antes de poder ayudarle. "
        "Si nos escribe por aquí le atendemos enseguida."
    ),
}

BODIES = {
    "message": _MESSAGE_BODY,
    "handoff": _MESSAGE_BODY,
    "error": _ERROR_BODY,
}

_BOOKING_UNKNOWN_BODY = {
    "en": (
        "Thank you for calling. Your reservation has been recorded. "
        "If you need to change it, write to us here."
    ),
    "es": (
        "Gracias por su llamada. Su reserva ha quedado registrada. "
        "Si necesita cambiarla, escríbanos por aquí."
    ),
}

_BOOKING_TEMPLATE = {
    "en": (
        "Thank you for calling. Your reservation is confirmed:\n"
        "📅 {when}\n"
        "🕙 {time}\n"
        "👥 {party_size} people\n\n"
        "If you need to change it, write to us here."
    ),
    "es": (
        "Gracias por su llamada. Su reserva queda confirmada:\n"
        "📅 {when}\n"
        "🕙 {time}\n"
        "👥 {party_size} personas\n\n"
        "Si necesita cambiarla, escríbanos por aquí."
    ),
}

DAYS = {
    "en": (
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ),
    "es": (
        "lunes",
        "martes",
        "miércoles",
        "jueves",
        "viernes",
        "sábado",
        "domingo",
    ),
}
MONTHS = {
    "en": (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
    "es": (
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ),
}


def _when(date, lang: str) -> str:
    day = DAYS[lang][date.weekday()]
    month = MONTHS[lang][date.month - 1]
    if lang == "es":
        return f"{day} {date.day} de {month}"
    return f"{day}, {month} {date.day}"


def _language_of(db: Session, call: VoiceCall) -> str:
    """The language the caller spoke, when the summary has a version in it."""
    from app.models.whatsapp import WhatsAppConversation

    conversation = (
        db.get(WhatsAppConversation, call.conversation_id)
        if call.conversation_id
        else None
    )
    lang = ((conversation.language if conversation else "") or "")[:2].lower()
    return lang if lang in _MESSAGE_BODY else DEFAULT_LANGUAGE


def _booking_body(db: Session, reservation_id: str | None, lang: str) -> str:
    """Repeat the booking back in writing, because the caller cannot re-listen."""
    reservation = db.get(Reservation, reservation_id) if reservation_id else None
    if reservation is None:
        # The outcome said a booking was made and the row is not there. Say the
        # true, vaguer thing rather than inventing details.
        return _BOOKING_UNKNOWN_BODY[lang]

    return _BOOKING_TEMPLATE[lang].format(
        when=_when(reservation.reservation_date, lang),
        time=str(reservation.reservation_start)[:5],
        party_size=reservation.party_size,
    )


def send_call_summary(db: Session, call: VoiceCall, customer_phone: str) -> None:
    """Write up a finished call, if there is anything to write up."""
    outcome = call.outcome or "abandoned"
    if outcome not in REPORTABLE:
        return

    conversation_id = call.conversation_id
    reservation_id = None
    if outcome == "reservation" and conversation_id:
        from app.models.whatsapp import WhatsAppConversation

        conversation = db.get(WhatsAppConversation, conversation_id)
        reservation_id = conversation.reservation_id if conversation else None

    lang = _language_of(db, call)
    body = (
        _booking_body(db, reservation_id, lang)
        if outcome == "reservation"
        else BODIES[outcome][lang]
    )

    try:
        sid = _send(customer_phone, body, restaurant_id=call.restaurant_id, db=db)
    except Exception:
        # The call is over and the booking, if any, is already made. A failed
        # summary must not undo either.
        logger.exception("Failed to send the voice-call summary for %s", call.call_sid)
        return

    if conversation_id:
        # Kept in the thread so the chat shows what the call ended with, and so
        # the delivery callback has a row to match.
        db.add(
            WhatsAppMessage(
                conversation_id=conversation_id,
                role="assistant",
                content=body,
                channel="chat",
                twilio_sid=sid,
            )
        )
        db.commit()
