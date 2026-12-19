"""
Transactional email delivery for reservation lifecycle events.

Provider: Resend HTTP API (best effort, non-blocking).
"""

from __future__ import annotations

import logging
from html import escape
from typing import TYPE_CHECKING
from uuid import uuid4

import httpx

from app.core.config import settings
from app.core.guest import email_recipient, is_web_guest
from app.core.security import create_guest_reservation_token
from app.services.outbound_retry import (
    MAX_ATTEMPTS,
    resend_status_is_retryable,
    wait_before_attempt,
)

if TYPE_CHECKING:
    from app.models.reservation import Reservation
    from app.models.restaurant import Restaurant
    from app.models.user import User
    from app.models.waitlist import WaitlistEntry

logger = logging.getLogger(__name__)

_RESEND_API_URL = "https://api.resend.com/emails"


def _resolve_lang(lang: str | None) -> str:
    # Emails exist in English and Spanish; anything else reads English.
    return lang if lang in ("es", "en") else "en"


def _email_disabled_reason() -> str | None:
    if not settings.EMAIL_ENABLED:
        return "EMAIL_ENABLED=false"
    if not settings.RESEND_API_KEY:
        return "RESEND_API_KEY is missing"
    return None


def _mask_recipient(address: str) -> str:
    """Only the domain of a recipient goes to the logs: `***@example.com`."""
    _, at, domain = address.rpartition("@")
    return f"***@{domain}" if at and domain else "***"


def _post_to_resend(event: str, to_email: str, payload: dict) -> httpx.Response | None:
    """POST to Resend, retrying a network failure, a 429 or a 5xx.

    One Idempotency-Key covers every attempt, so a retry after a timeout in
    which Resend did accept the email never sends it twice. None when the last
    attempt could not reach Resend or an unexpected error stopped the send.
    """
    headers = {
        "Authorization": f"Bearer {settings.RESEND_API_KEY}",
        "Content-Type": "application/json",
        "Idempotency-Key": str(uuid4()),
    }
    response = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        wait_before_attempt(attempt)
        try:
            response = httpx.post(
                _RESEND_API_URL, headers=headers, json=payload, timeout=5.0
            )
        except httpx.TransportError:
            # Timeouts and connection failures.
            response = None
            if attempt < MAX_ATTEMPTS:
                logger.warning(
                    "Email retry event=%s to=%s attempt=%d reason=network",
                    event,
                    _mask_recipient(to_email),
                    attempt,
                )
                continue
            logger.exception(
                "Email failed event=%s to=%s", event, _mask_recipient(to_email)
            )
            return None
        except Exception:
            logger.exception(
                "Email failed event=%s to=%s", event, _mask_recipient(to_email)
            )
            return None
        if resend_status_is_retryable(response.status_code) and attempt < MAX_ATTEMPTS:
            logger.warning(
                "Email retry event=%s to=%s attempt=%d status=%s",
                event,
                _mask_recipient(to_email),
                attempt,
                response.status_code,
            )
            continue
        return response
    return response


def _send_email(
    *,
    event: str,
    to_email: str,
    subject: str,
    html: str,
    reply_to: str | None = None,
) -> bool:
    """Send through Resend. `reply_to` overrides settings.EMAIL_REPLY_TO."""
    if not to_email:
        logger.info("Email skipped event=%s reason=missing-recipient", event)
        return False

    disabled_reason = _email_disabled_reason()
    if disabled_reason:
        logger.info(
            "Email skipped event=%s to=%s reason=%s",
            event,
            _mask_recipient(to_email),
            disabled_reason,
        )
        return False

    payload = {
        "from": settings.email_from,
        "to": [to_email],
        "subject": subject,
        "html": html,
    }
    if reply_to or settings.EMAIL_REPLY_TO:
        payload["reply_to"] = reply_to or settings.EMAIL_REPLY_TO

    logger.info("Email attempt event=%s to=%s", event, _mask_recipient(to_email))
    response = _post_to_resend(event, to_email, payload)
    if response is None:
        return False

    if response.status_code >= 300:
        logger.error(
            "Email failed event=%s to=%s status=%s body=%s",
            event,
            _mask_recipient(to_email),
            response.status_code,
            response.text[:400],
        )
        return False

    logger.info("Email sent event=%s to=%s", event, _mask_recipient(to_email))
    return True


def _labels(lang: str) -> dict[str, str]:
    if lang == "en":
        return {
            "restaurant": "Restaurant",
            "date": "Date",
            "time": "Time",
            "party_size": "Party size",
            "contact": "Restaurant contact",
            "contact_none": "Not available",
            "phone": "Phone",
            "email": "Email",
            "website": "Website",
            "team_signoff": f"{settings.APP_NAME} Team",
        }
    return {
        "restaurant": "Restaurante",
        "date": "Fecha",
        "time": "Hora",
        "party_size": "Comensales",
        "contact": "Contacto del restaurante",
        "contact_none": "No disponible",
        "phone": "Telefono",
        "email": "Email",
        "website": "Web",
        "team_signoff": f"Equipo {settings.APP_NAME}",
    }


def _fmt_date(value) -> str:
    return value.strftime("%d/%m/%Y")


def _fmt_time(value, lang: str = "en") -> str:
    if isinstance(value, str):
        return value
    return value.strftime("%H:%M")


def _restaurant_name(restaurant: "Restaurant | None") -> str:
    if not restaurant or not restaurant.name:
        return settings.APP_NAME
    return str(restaurant.name)


def _restaurant_contact_html(restaurant: "Restaurant | None", lang: str) -> str:
    labels = _labels(lang)
    lines: list[str] = []
    if restaurant:
        if restaurant.phone:
            lines.append(f"{labels['phone']}: {escape(str(restaurant.phone))}")
        if restaurant.email:
            lines.append(f"{labels['email']}: {escape(str(restaurant.email))}")
        if restaurant.website:
            lines.append(f"{labels['website']}: {escape(str(restaurant.website))}")
    if not lines:
        return labels["contact_none"]
    return "<br/>".join(lines)


def _build_reservation_html(
    *,
    lang: str,
    heading: str,
    intro: str,
    restaurant_name: str,
    reservation_date: str,
    reservation_time: str,
    party_size: int,
    contact_html: str,
    cta_url: str = "",
    cta_text: str = "",
) -> str:
    labels = _labels(lang)
    footer_text = (
        f"{settings.APP_NAME} · Restaurant reservation system"
        if lang == "en"
        else f"{settings.APP_NAME} · Sistema de reservas para restaurantes"
    )
    cta_block = (
        f"""
  <div style="text-align:center;margin:0 0 28px 0">
    <a href="{escape(cta_url)}" style="display:inline-block;background:#ea580c;color:#ffffff;text-decoration:none;padding:13px 28px;border-radius:10px;font-weight:600;font-size:15px">{escape(cta_text)}</a>
  </div>"""
        if cta_url and cta_text
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0"></head>
<body style="margin:0;padding:0;background:#f5f5f4;font-family:Arial,Helvetica,sans-serif">
  <div style="max-width:620px;margin:32px auto;background:#ffffff;border-radius:16px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,0.08)">

    <!-- Header -->
    <div style="background:#ea580c;padding:24px 32px">
      <span style="color:#ffffff;font-size:20px;font-weight:700;letter-spacing:-0.3px">🍽️ {escape(settings.APP_NAME)}</span>
    </div>

    <!-- Body -->
    <div style="padding:32px">
      <h1 style="margin:0 0 8px 0;font-size:22px;font-weight:700;color:#1c1917">{escape(heading)}</h1>
      <p style="margin:0 0 24px 0;font-size:15px;color:#57534e;line-height:1.6">{escape(intro)}</p>

      <!-- Reservation details card -->
      <div style="background:#fafaf9;border:1px solid #e7e5e4;border-radius:12px;overflow:hidden;margin:0 0 24px 0">
        <div style="padding:14px 20px;border-bottom:1px solid #e7e5e4;background:#fff7ed">
          <span style="font-weight:600;font-size:13px;color:#9a3412;text-transform:uppercase;letter-spacing:0.5px">{escape(restaurant_name)}</span>
        </div>
        <table style="width:100%;border-collapse:collapse">
          <tr>
            <td style="padding:12px 20px;font-size:13px;color:#78716c;width:40%;border-bottom:1px solid #f5f5f4">{labels["date"]}</td>
            <td style="padding:12px 20px;font-size:14px;color:#1c1917;font-weight:600;border-bottom:1px solid #f5f5f4">{escape(reservation_date)}</td>
          </tr>
          <tr>
            <td style="padding:12px 20px;font-size:13px;color:#78716c;border-bottom:1px solid #f5f5f4">{labels["time"]}</td>
            <td style="padding:12px 20px;font-size:14px;color:#1c1917;font-weight:600;border-bottom:1px solid #f5f5f4">{escape(reservation_time)}</td>
          </tr>
          <tr>
            <td style="padding:12px 20px;font-size:13px;color:#78716c">{labels["party_size"]}</td>
            <td style="padding:12px 20px;font-size:14px;color:#1c1917;font-weight:600">{party_size}</td>
          </tr>
        </table>
      </div>

      {cta_block}

      <!-- Contact -->
      <div style="border-top:1px solid #f5f5f4;padding-top:20px">
        <p style="margin:0 0 6px 0;font-size:13px;font-weight:600;color:#44403c">{labels["contact"]}</p>
        <p style="margin:0;font-size:13px;color:#78716c;line-height:1.7">{contact_html}</p>
      </div>
    </div>

    <!-- Footer -->
    <div style="background:#fafaf9;border-top:1px solid #f5f5f4;padding:20px 32px;text-align:center">
      <p style="margin:0;font-size:12px;color:#a8a29e">{footer_text}</p>
    </div>

  </div>
</body>
</html>""".strip()


def guest_cancel_url(reservation: "Reservation", lang: str | None = None) -> str:
    """The private page where a guest without an account cancels a booking.

    The token goes in the fragment, so it never reaches a server log.
    """
    token = create_guest_reservation_token(reservation)
    return f"{settings.PUBLIC_URL.rstrip('/')}/cancel-booking#t={token}"


def _guest_cancel_cta(
    user: "User", reservation: "Reservation", locale: str
) -> tuple[str, str]:
    """(url, button text) for a guest's email; empty for an account holder,
    who manages bookings in their account."""
    if not is_web_guest(user):
        return "", ""
    text = "Cancel my reservation" if locale == "en" else "Anular mi reserva"
    return guest_cancel_url(reservation, locale), text


def send_reservation_confirmation(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> bool:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(reservation.reservation_date)
    time_text = _fmt_time(reservation.reservation_start, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    if locale == "en":
        subject = f"Reservation confirmed at {restaurant_name}"
        heading = "Reservation confirmed"
        intro = "Your reservation has been successfully confirmed."
    else:
        subject = f"Reserva confirmada en {restaurant_name}"
        heading = "Reserva confirmada"
        intro = "Tu reserva ha sido confirmada correctamente."

    cta_url, cta_text = _guest_cancel_cta(user, reservation, locale)
    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=reservation.party_size,
        contact_html=contact_html,
        cta_url=cta_url,
        cta_text=cta_text,
    )
    return _send_email(
        event="reservation_confirmation",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def send_reservation_update(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> bool:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(reservation.reservation_date)
    time_text = _fmt_time(reservation.reservation_start, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    if locale == "en":
        subject = f"Reservation updated at {restaurant_name}"
        heading = "Reservation updated"
        intro = "Your reservation details have been updated."
    else:
        subject = f"Reserva actualizada en {restaurant_name}"
        heading = "Reserva actualizada"
        intro = "Los datos de tu reserva han sido actualizados."

    # A new link: the old one expires from the booking's original date.
    cta_url, cta_text = _guest_cancel_cta(user, reservation, locale)
    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=reservation.party_size,
        contact_html=contact_html,
        cta_url=cta_url,
        cta_text=cta_text,
    )
    return _send_email(
        event="reservation_update",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def send_reservation_cancellation(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> bool:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(reservation.reservation_date)
    time_text = _fmt_time(reservation.reservation_start, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    if locale == "en":
        subject = f"Reservation cancelled at {restaurant_name}"
        heading = "Reservation cancelled"
        intro = "Your reservation has been cancelled."
    else:
        subject = f"Reserva cancelada en {restaurant_name}"
        heading = "Reserva cancelada"
        intro = "Tu reserva ha sido cancelada."

    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=reservation.party_size,
        contact_html=contact_html,
    )
    return _send_email(
        event="reservation_cancellation",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def send_waitlist_slot_available(
    user: "User",
    waitlist_entry: "WaitlistEntry",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> bool:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(waitlist_entry.requested_date)
    time_text = _fmt_time(waitlist_entry.requested_time, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    booking_url = (
        f"{settings.PUBLIC_URL}/book/{restaurant.slug}"
        if restaurant and restaurant.slug
        else ""
    )

    if locale == "en":
        subject = f"Table available at {restaurant_name}"
        heading = "A table is available for you"
        intro = "Good news — a table matching your waitlist request is now available. Book it before it's gone."
        cta_text = "Book now →"
    else:
        subject = f"¡Mesa disponible en {restaurant_name}!"
        heading = "¡Hay una mesa disponible para ti!"
        intro = "Buenas noticias — hay una mesa disponible para tu solicitud en lista de espera. Resérvala antes de que se ocupe."
        cta_text = "Reservar ahora →"

    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=waitlist_entry.party_size,
        contact_html=contact_html,
        cta_url=booking_url,
        cta_text=cta_text,
    )
    return _send_email(
        event="waitlist_slot_available",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def email_reservation_confirmed(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> None:
    send_reservation_confirmation(user, reservation, restaurant, lang)


def email_reservation_cancelled(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> None:
    send_reservation_cancellation(user, reservation, restaurant, lang)


def email_reservation_reminder(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> None:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(reservation.reservation_date)
    time_text = _fmt_time(reservation.reservation_start, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    if locale == "en":
        subject = f"Reservation reminder for {restaurant_name}"
        heading = "Reservation reminder"
        intro = "Friendly reminder for your upcoming reservation."
    else:
        subject = f"Recordatorio de reserva en {restaurant_name}"
        heading = "Recordatorio de reserva"
        intro = "Te recordamos tu proxima reserva."

    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=reservation.party_size,
        contact_html=contact_html,
    )
    _send_email(
        event="reservation_reminder",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def send_review_request(
    user: "User",
    reservation: "Reservation",
    restaurant: "Restaurant | None",
    lang: str = "en",
) -> bool:
    locale = _resolve_lang(lang)
    restaurant_name = _restaurant_name(restaurant)
    date_text = _fmt_date(reservation.reservation_date)
    time_text = _fmt_time(reservation.reservation_start, locale)
    contact_html = _restaurant_contact_html(restaurant, locale)

    if locale == "en":
        subject = f"How was your experience at {restaurant_name}?"
        heading = "We'd love your feedback"
        intro = (
            "Thank you for dining with us. We'd love to know how your experience was."
        )
    else:
        subject = f"¿Cómo fue tu experiencia en {restaurant_name}?"
        heading = "Nos encantaría conocer tu opinión"
        intro = "Gracias por visitarnos. Cuéntanos cómo fue tu experiencia."

    html = _build_reservation_html(
        lang=locale,
        heading=heading,
        intro=intro,
        restaurant_name=restaurant_name,
        reservation_date=date_text,
        reservation_time=time_text,
        party_size=reservation.party_size,
        contact_html=contact_html,
    )
    return _send_email(
        event="review_request",
        to_email=email_recipient(user),
        subject=subject,
        html=html,
    )


def email_password_reset(to_email: str, reset_url: str, lang: str = "en") -> None:
    locale = _resolve_lang(lang)
    if locale == "en":
        subject = f"Reset your {settings.APP_NAME} password"
        heading = "Reset your password"
        body = f"We received a request to reset your {settings.APP_NAME} password."
        button_text = "Set a new password"
    else:
        subject = f"Restablece tu contrasena de {settings.APP_NAME}"
        heading = "Restablece tu contrasena"
        body = f"Hemos recibido una solicitud para cambiar tu contrasena de {settings.APP_NAME}."
        button_text = "Crear nueva contrasena"

    html = f"""
<div style="font-family:Arial,sans-serif;max-width:620px;margin:0 auto;padding:24px;color:#1f2937">
  <h2 style="margin:0 0 16px 0;color:#ea580c">{escape(heading)}</h2>
  <p style="margin:0 0 16px 0">{escape(body)}</p>
  <p style="margin:0 0 16px 0">
    <a href="{escape(reset_url)}" style="display:inline-block;background:#ea580c;color:#fff;text-decoration:none;padding:10px 16px;border-radius:8px">{escape(button_text)}</a>
  </p>
  <p style="margin:0;color:#6b7280;font-size:13px">{escape(settings.APP_NAME)}</p>
</div>
""".strip()

    _send_email(event="password_reset", to_email=to_email, subject=subject, html=html)


_ESCALATION_CHANNEL_LABEL = {
    "whatsapp": "WhatsApp",
    "voice": "Llamada de voz",
}


_ESCALATION_TEXT = {
    "es": {
        "reason": "Motivo",
        "channel": "Canal",
        "reference": "Referencia de la conversación",
        "heading": "Un cliente necesita que lo atienda una persona",
        "intro": "El asistente de IA de {name} no ha podido resolver una conversación y la ha pasado a vuestro equipo.",
        "subject": "{app}: un cliente necesita atención en {name}",
    },
    "en": {
        "reason": "Reason",
        "channel": "Channel",
        "reference": "Conversation reference",
        "heading": "A guest needs a person to reply",
        "intro": "The AI assistant at {name} couldn't resolve a conversation and has handed it to your team.",
        "subject": "{app}: a guest at {name} needs a person",
    },
}
_ESCALATION_CHANNEL_LABEL_EN = {"whatsapp": "WhatsApp", "voice": "Phone call"}


def email_concierge_escalation(
    to_email: str,
    restaurant_name: str,
    reason: str,
    channel: str,
    conversation_id: str,
    lang: str = "en",
) -> bool:
    """Tell a restaurant the AI concierge handed a conversation over to its staff.

    The reason is text the model wrote, so it is escaped like any other value.
    There is no page to link to for a conversation, so it goes by reference.
    `lang` is the owner's language: English or Spanish.
    """
    lang = lang if lang in _ESCALATION_TEXT else "en"
    text = _ESCALATION_TEXT[lang]
    labels = _ESCALATION_CHANNEL_LABEL_EN if lang == "en" else _ESCALATION_CHANNEL_LABEL
    rows = [
        (text["reason"], reason),
        (text["channel"], labels.get(channel, channel)),
        (text["reference"], conversation_id),
    ]
    table = "".join(
        f'<tr><td style="padding:4px 12px 4px 0;color:#6b7280;vertical-align:top">{escape(str(k))}</td><td>{escape(str(v))}</td></tr>'
        for k, v in rows
    )
    html = f"""
<div style="font-family:Arial,sans-serif;max-width:620px;margin:0 auto;padding:24px;color:#1f2937">
  <h2 style="margin:0 0 16px 0;color:#ea580c">{escape(text["heading"])}</h2>
  <p style="margin:0 0 16px 0">{escape(text["intro"]).format(name=escape(restaurant_name))}</p>
  <table style="border-collapse:collapse;font-size:14px">{table}</table>
  <p style="margin:16px 0 0 0;color:#6b7280;font-size:13px">{escape(settings.APP_NAME)}</p>
</div>
""".strip()
    return _send_email(
        event="concierge_escalation",
        to_email=to_email,
        subject=text["subject"].format(app=settings.APP_NAME, name=restaurant_name),
        html=html,
    )
