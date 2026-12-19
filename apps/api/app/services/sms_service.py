"""
SMS delivery via Twilio.

Skips silently when TWILIO_ACCOUNT_SID is not configured (dev/test environments).
"""

from __future__ import annotations
from typing import TYPE_CHECKING

from app.core.config import settings
from app.services.phone_identity import phone_is_proven

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.reservation import Reservation
    from app.models.restaurant import Restaurant


def _send(to: str, body: str) -> None:
    """Send a single SMS. No-op when Twilio is not configured."""
    if not settings.TWILIO_ACCOUNT_SID:
        return
    from twilio.rest import Client

    Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN).messages.create(
        body=body,
        from_=settings.TWILIO_FROM_NUMBER,
        to=to,
    )


def _tmpl(key: str, lang: str, **kwargs) -> str:
    from app.services.notification_service import _t

    return _t(key, lang, **kwargs)["sms"]


def sms_reservation_confirmed(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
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
    _send(user.phone, body)


def sms_reservation_cancelled(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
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
    _send(user.phone, body)


def sms_reservation_reminder(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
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
    _send(user.phone, body)
