"""The one polite reply a diner gets from a WhatsApp number when the AI is off.

Before: silence, which reads as being ignored. One reply per diner per restaurant
per 24 h, so a diner's follow-ups don't each trigger it. The throttle is in
process memory: a redeploy can let one extra reply through, which is harmless.
"""

import time

from app.core.config import settings
from app.services import whatsapp_service

NO_AI_WINDOW_SECONDS = 24 * 3600
_last_reply: dict[tuple[str, str], float] = {}


def should_reply(restaurant_id: str, phone: str, now: float | None = None) -> bool:
    current = time.time() if now is None else now
    key = (restaurant_id, phone)
    last = _last_reply.get(key)
    if last is not None and current - last < NO_AI_WINDOW_SECONDS:
        return False
    _last_reply[key] = current
    return True


_TEXT = {
    "en": {
        "intro": "This number does not take bookings over WhatsApp. You can book at {url}",
        "phone": " or call the restaurant on {phone}",
    },
    "es": {
        "intro": "Este número no atiende reservas por WhatsApp. Puedes reservar en {url}",
        "phone": " o llamar al restaurante al {phone}",
    },
}


def reply_text(restaurant) -> str:
    base = settings.PUBLIC_URL.rstrip("/")
    locale = (getattr(restaurant, "default_locale", None) or settings.DEFAULT_LOCALE)[
        :2
    ]
    text = _TEXT.get(locale, _TEXT["en"])
    reply = text["intro"].format(url=f"{base}/book/{restaurant.slug}")
    if getattr(restaurant, "phone", None):
        reply += text["phone"].format(phone=restaurant.phone)
    return reply + "."


def send(to_number: str, restaurant, *, sender: str | None = None, db=None) -> None:
    """Reply once. `sender` is the restaurant's number, already read from the table.

    The webhook closes its session before this background task runs, so the
    number has to travel as a string. `db` is for a caller that still has one.
    """
    whatsapp_service._send(
        to_number,
        reply_text(restaurant),
        restaurant_id=getattr(restaurant, "id", None),
        from_number=sender,
        db=db,
    )
