"""
WhatsApp delivery via Twilio WhatsApp API.

Skips silently when TWILIO_ACCOUNT_SID, TWILIO_WHATSAPP_FROM, or
WHATSAPP_ENABLED is not configured (dev/test environments).

The sender is the restaurant's own row in `whatsapp_numbers`. The global
TWILIO_WHATSAPP_FROM is only the fallback for a restaurant that has none.
"""

from __future__ import annotations
from typing import TYPE_CHECKING

import logging

from app.core.config import settings
from app.models.whatsapp import WhatsAppNumber
from app.services.outbound_retry import (
    MAX_ATTEMPTS,
    TWILIO_RETRYABLE_STATUSES,
    wait_before_attempt,
)
from app.services.phone_identity import phone_is_proven

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from app.models.user import User
    from app.models.reservation import Reservation
    from app.models.restaurant import Restaurant


logger = logging.getLogger(__name__)


def _whatsapp_capable() -> bool:
    return bool(
        settings.WHATSAPP_ENABLED
        and settings.TWILIO_ACCOUNT_SID
        and settings.TWILIO_WHATSAPP_FROM
    )


def _status_callback_url() -> str | None:
    """Where Twilio reports delivery, or None when we are not reachable.

    Twilio rejects a callback it cannot reach, and that rejection fails the
    whole send — losing the reply to learn its status is a bad trade, so in dev
    we simply go without.
    """
    api_url = (settings.API_URL or "").rstrip("/")
    if not api_url.startswith("https://"):
        return None
    return f"{api_url}/webhooks/whatsapp/status"


def _wa(number: str) -> str:
    number = number.strip()
    if number.startswith("whatsapp:"):
        return number
    return f"whatsapp:{number}"


def _sender_for(
    *,
    restaurant_id: str | None,
    db: "Session | None",
    from_number: str | None,
) -> str:
    """The restaurant's WhatsApp number, or the global sender.

    `from_number` is a number the caller already read from `whatsapp_numbers`
    and kept as a plain string, for a send that runs after that session closed.
    """
    if from_number and from_number.strip():
        return from_number
    number = None
    if restaurant_id and db is not None:
        number = (
            db.query(WhatsAppNumber.phone_number)
            .filter(
                WhatsAppNumber.restaurant_id == restaurant_id,
                WhatsAppNumber.is_active.is_(True),
            )
            .scalar()
        )
    if number:
        return number
    if restaurant_id:
        logger.warning(
            "Restaurant %s has no active WhatsApp number; "
            "falling back to TWILIO_WHATSAPP_FROM",
            restaurant_id,
        )
    return settings.TWILIO_WHATSAPP_FROM


def _twilio_may_retry(exc: Exception) -> bool:
    """True only when the failure proves Twilio created no message.

    Twilio has no idempotency key: retrying after a read timeout or a 500 could
    deliver the same WhatsApp twice, so those are final.
    """
    from requests.exceptions import ConnectTimeout
    from twilio.base.exceptions import TwilioRestException

    if isinstance(exc, ConnectTimeout):
        return True
    return (
        isinstance(exc, TwilioRestException) and exc.status in TWILIO_RETRYABLE_STATUSES
    )


def _create_with_retry(client, **kwargs):
    """messages.create(), retried while Twilio is unreachable or busy."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_before_attempt(attempt)
        try:
            return client.messages.create(**kwargs)
        except Exception as exc:
            if attempt == MAX_ATTEMPTS or not _twilio_may_retry(exc):
                raise
            logger.warning(
                "WhatsApp retry attempt=%d reason=%s",
                attempt,
                getattr(exc, "status", type(exc).__name__),
            )
    raise AssertionError("unreachable")


def _send(
    to_number: str,
    body: str,
    *,
    restaurant_id: str | None = None,
    db: "Session | None" = None,
    from_number: str | None = None,
) -> str | None:
    """Send a WhatsApp message, returning Twilio's SID.

    No-op (None) when Twilio WhatsApp is not configured. The sender is the
    restaurant's active `whatsapp_numbers` row when one is known, and
    TWILIO_WHATSAPP_FROM otherwise.
    """
    if not _whatsapp_capable():
        return None
    from twilio.rest import Client

    sender = _sender_for(restaurant_id=restaurant_id, db=db, from_number=from_number)
    if not sender:
        return None
    from_wa = _wa(sender)
    to_wa = _wa(to_number)
    extra = {}
    callback = _status_callback_url()
    if callback:
        extra["status_callback"] = callback
    client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    message = _create_with_retry(client, body=body, from_=from_wa, to=to_wa, **extra)

    # The response was previously discarded, which made a whole class of failure
    # invisible. messages.create() only reports that Twilio ACCEPTED the message;
    # WhatsApp delivery happens afterwards and can fail on Meta's side — outside
    # the 24-hour service window, an unreachable recipient — without ever raising
    # here. The symptom is a reply stored in our database, no error in our logs,
    # and nothing on the diner's phone.
    #
    # Logging the SID and the status Twilio assigned at least makes the message
    # findable in their console. A "queued"/"accepted" status that never becomes
    # "delivered" is the signature of that failure.
    logger.info(
        "WhatsApp send accepted sid=%s status=%s from=%s to=%s chars=%d",
        getattr(message, "sid", None),
        getattr(message, "status", None),
        from_wa,
        to_wa,
        len(body),
    )
    return getattr(message, "sid", None)


def _tmpl(key: str, lang: str, **kwargs) -> str:
    from app.services.notification_service import _t

    return _t(key, lang, **kwargs)["sms"]


# (apology, call line, retry line) per diner locale.
_UNAVAILABLE_TEXT = {
    "en": (
        "Sorry, I can't reply automatically right now.",
        " Call us on {phone} and we'll help you straight away.",
        " Please try again in a few minutes.",
    ),
    "es": (
        "Perdona, ahora mismo no puedo responderte automáticamente.",
        " Llámanos al {phone} y te atendemos enseguida.",
        " Inténtalo de nuevo en unos minutos.",
    ),
}


def whatsapp_concierge_unavailable(
    to_number: str,
    restaurant_phone: str | None = None,
    *,
    restaurant_id: str | None = None,
    db: "Session | None" = None,
    locale: str = "en",
) -> str:
    """Tell a diner we cannot answer right now, and return what was sent.

    Without this a concierge failure is invisible from the diner's side: they
    message a restaurant and nothing comes back, which reads as being ignored
    rather than as a system fault. This is the one message that still has to go
    out when the AI cannot run at all — an exhausted API balance, a rate limit,
    an upstream outage.

    Safe to send as free text: it is only ever a reply to a message the diner
    just sent, so it falls inside WhatsApp's 24-hour service window and needs
    no approved template.
    """
    sorry, call, retry = _UNAVAILABLE_TEXT.get(locale[:2], _UNAVAILABLE_TEXT["en"])
    body = sorry
    body += call.format(phone=restaurant_phone) if restaurant_phone else retry
    _send(to_number, body, restaurant_id=restaurant_id, db=db)
    return body


def whatsapp_reservation_confirmed(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
    *,
    db: "Session | None" = None,
) -> None:
    if not user.phone or not phone_is_proven(user):
        return
    body = _tmpl(
        "reservation_confirmed",
        lang,
        party_size=reservation.party_size,
        date=reservation.reservation_date.strftime("%d/%m/%Y"),
        time=reservation.reservation_start.strftime("%H:%M"),
        restaurant=getattr(restaurant, "name", ""),
    )
    _send(
        user.phone,
        body,
        restaurant_id=getattr(restaurant, "id", None),
        db=db,
    )


def whatsapp_reservation_cancelled(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
    *,
    db: "Session | None" = None,
) -> None:
    if not user.phone or not phone_is_proven(user):
        return
    body = _tmpl(
        "reservation_cancelled",
        lang,
        date=reservation.reservation_date.strftime("%d/%m/%Y"),
        time=reservation.reservation_start.strftime("%H:%M"),
        restaurant=getattr(restaurant, "name", ""),
    )
    _send(
        user.phone,
        body,
        restaurant_id=getattr(restaurant, "id", None),
        db=db,
    )


def whatsapp_reservation_reminder(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
    *,
    db: "Session | None" = None,
) -> None:
    if not user.phone or not phone_is_proven(user):
        return
    body = _tmpl(
        "reservation_reminder",
        lang,
        party_size=reservation.party_size,
        date=reservation.reservation_date.strftime("%d/%m/%Y"),
        time=reservation.reservation_start.strftime("%H:%M"),
        restaurant=getattr(restaurant, "name", ""),
    )
    _send(
        user.phone,
        body,
        restaurant_id=getattr(restaurant, "id", None),
        db=db,
    )
