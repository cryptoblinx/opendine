"""
Notification service.

Writes in-app notifications and triggers best-effort outbound notifications
(SMS and email) without breaking business flows.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session

from app.core.config import settings

from app.models.notification import Notification
from app.models.reservation import Reservation
from app.models.waitlist import WaitlistEntry

if TYPE_CHECKING:
    from app.models.restaurant import Restaurant

logger = logging.getLogger(__name__)


_TEMPLATES: dict[str, dict[str, dict[str, str]]] = {
    "reservation_confirmed": {
        "es": {
            "title": "Reserva confirmada",
            "body": "Tu reserva para {party_size} persona(s) el {date} a las {time} ha sido confirmada.",
            "sms": "Reserva confirmada en {restaurant} para {party_size} pers. el {date} a las {time}.",
            "email_subject": "Reserva confirmada en {restaurant}",
        },
        "en": {
            "title": "Reservation confirmed",
            "body": "Your reservation for {party_size} guest(s) on {date} at {time} has been confirmed.",
            "sms": "Reservation confirmed at {restaurant} for {party_size} guest(s) on {date} at {time}.",
            "email_subject": "Reservation confirmed at {restaurant}",
        },
        "ar": {
            "title": "تم تأكيد الحجز",
            "body": "تم تأكيد حجزك لـ {party_size} شخص يوم {date} الساعة {time}.",
            "sms": "تم تأكيد حجزك في {restaurant} لـ {party_size} شخص يوم {date} الساعة {time}.",
            "email_subject": "تم تأكيد حجزك في {restaurant}",
        },
    },
    "reservation_updated": {
        "es": {
            "title": "Reserva actualizada",
            "body": "Tu reserva en {restaurant} para el {date} a las {time} ha sido actualizada.",
            "sms": "Tu reserva en {restaurant} del {date} a las {time} ha sido actualizada.",
            "email_subject": "Reserva actualizada en {restaurant}",
        },
        "en": {
            "title": "Reservation updated",
            "body": "Your reservation at {restaurant} on {date} at {time} has been updated.",
            "sms": "Your reservation at {restaurant} on {date} at {time} has been updated.",
            "email_subject": "Reservation updated at {restaurant}",
        },
        "ar": {
            "title": "تم تعديل الحجز",
            "body": "تم تعديل حجزك في {restaurant} يوم {date} الساعة {time}.",
            "sms": "تم تعديل حجزك في {restaurant} يوم {date} الساعة {time}.",
            "email_subject": "تم تعديل حجزك في {restaurant}",
        },
    },
    "reservation_cancelled": {
        "es": {
            "title": "Reserva cancelada",
            "body": "Tu reserva del {date} a las {time} ha sido cancelada. Si no la cancelaste tu, contacta con el restaurante.",
            "sms": "Tu reserva en {restaurant} del {date} a las {time} ha sido cancelada.",
            "email_subject": "Reserva cancelada en {restaurant}",
        },
        "en": {
            "title": "Reservation cancelled",
            "body": "Your reservation on {date} at {time} has been cancelled. If you did not cancel, please contact the restaurant.",
            "sms": "Your reservation at {restaurant} on {date} at {time} has been cancelled.",
            "email_subject": "Reservation cancelled at {restaurant}",
        },
        "ar": {
            "title": "تم إلغاء الحجز",
            "body": "تم إلغاء حجزك يوم {date} الساعة {time}. إذا لم تقم بالإلغاء بنفسك، يُرجى التواصل مع المطعم.",
            "sms": "تم إلغاء حجزك في {restaurant} يوم {date} الساعة {time}.",
            "email_subject": "تم إلغاء حجزك في {restaurant}",
        },
    },
    "reservation_reminder": {
        "es": {
            "title": "Recordatorio de reserva",
            "body": "Manana tienes una reserva para {party_size} persona(s) a las {time}. Te esperamos.",
            "sms": "Recordatorio: manana tienes reserva en {restaurant} para {party_size} pers. a las {time}.",
            "email_subject": "Recordatorio: tu reserva en {restaurant} es manana",
        },
        "en": {
            "title": "Reservation reminder",
            "body": "You have a reservation tomorrow for {party_size} guest(s) at {time}. See you then.",
            "sms": "Reminder: tomorrow you have a reservation at {restaurant} for {party_size} guest(s) at {time}.",
            "email_subject": "Reminder: your reservation at {restaurant} is tomorrow",
        },
        "ar": {
            "title": "تذكير بالحجز",
            "body": "لديك حجز غدًا لـ {party_size} شخص الساعة {time}. بانتظارك.",
            "sms": "تذكير: لديك حجز غدًا في {restaurant} لـ {party_size} شخص الساعة {time}.",
            "email_subject": "تذكير: حجزك في {restaurant} غدًا",
        },
    },
    "waitlist_open": {
        "es": {
            "title": "Mesa disponible",
            "body": "Se ha liberado una mesa en {restaurant} para {party_size} persona(s). Reserva ahora antes de que se llene.",
            "sms": "Mesa disponible en {restaurant} para {party_size} pers. Reserva rapido.",
            "email_subject": "Mesa disponible en {restaurant}",
        },
        "en": {
            "title": "Table available",
            "body": "A table has opened up at {restaurant} for {party_size} guest(s). Book now before it fills up.",
            "sms": "Table available at {restaurant} for {party_size} guest(s). Book quickly.",
            "email_subject": "Table available at {restaurant}",
        },
        "ar": {
            "title": "طاولة متاحة",
            "body": "أصبحت هناك طاولة متاحة في {restaurant} لـ {party_size} شخص. احجز الآن قبل أن تُحجز.",
            "sms": "طاولة متاحة في {restaurant} لـ {party_size} شخص. احجز بسرعة.",
            "email_subject": "طاولة متاحة في {restaurant}",
        },
    },
}


EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"


def _send_expo_push(token: str, title: str, body: str, data: dict[str, Any]) -> None:
    import httpx

    payload = {
        "to": token,
        "title": title,
        "body": body,
        "data": data,
        "sound": "default",
        "channelId": "reservations",
    }
    try:
        httpx.post(EXPO_PUSH_URL, json=payload, timeout=10)
    except Exception:
        logger.exception("Expo Push API call failed token=%s", token[:30])


def _t(key: str, lang: str, **kwargs: Any) -> dict[str, str]:
    # A language a template has no entry for reads as English.
    variants = _TEMPLATES[key]
    template = variants[lang if lang in variants else "en"]
    return {k: v.format(**kwargs) for k, v in template.items()}


def create_notification(
    db: Session,
    *,
    user_id: str,
    type: str,
    title: str,
    body: str,
    data: dict[str, Any] | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        type=type,
        title=title,
        body=body,
        data=data,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification


def get_user_notifications(
    db: Session,
    user_id: str,
    *,
    unread_only: bool = False,
    skip: int = 0,
    limit: int = 30,
) -> tuple[list[Notification], int]:
    q = db.query(Notification).filter(Notification.user_id == user_id)
    if unread_only:
        q = q.filter(Notification.is_read.is_(False))
    total = q.count()
    items = q.order_by(Notification.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


def get_unread_count(db: Session, user_id: str) -> int:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .count()
    )


def mark_as_read(
    db: Session, notification_id: str, user_id: str
) -> Notification | None:
    notification = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user_id)
        .first()
    )
    if notification:
        notification.is_read = True
        db.commit()
        db.refresh(notification)
    return notification


def mark_all_as_read(db: Session, user_id: str) -> int:
    count = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .update({"is_read": True})
    )
    db.commit()
    return count


def _reservation_ctx(reservation: Reservation) -> tuple[str, str, str, str]:
    date_str = reservation.reservation_date.strftime("%d/%m/%Y")
    time_str = reservation.reservation_start.strftime("%H:%M")
    restaurant = getattr(reservation, "restaurant", None)
    preferred = (
        getattr(reservation, "user", None) and reservation.user.preferred_language
    )
    lang = diner_language(preferred, restaurant)
    restaurant_name = (restaurant and restaurant.name) or ""
    return date_str, time_str, lang, restaurant_name


def email_language(lang: str) -> str:
    """The HTML emails exist in Spanish and English only: anything else gets English."""
    return lang if lang in ("es", "en") else "en"


# Languages the diner notification templates exist in.
DINER_LANGUAGES = ("en", "es", "ar")


def diner_language(preferred: str | None, restaurant: object) -> str:
    """The language a diner's messages go out in.

    The diner's own language when the templates exist in it; otherwise the
    restaurant's default language; otherwise the instance default; otherwise
    English.
    """
    if preferred in DINER_LANGUAGES:
        return preferred
    for candidate in (
        getattr(restaurant, "default_locale", None),
        settings.DEFAULT_LOCALE,
    ):
        if candidate in DINER_LANGUAGES:
            return candidate
    return "en"


def send_reservation_confirmation(
    db: Session, reservation: Reservation
) -> Notification:
    date_str, time_str, lang, restaurant_name = _reservation_ctx(reservation)
    tmpl = _t(
        "reservation_confirmed",
        lang,
        party_size=reservation.party_size,
        date=date_str,
        time=time_str,
        restaurant=restaurant_name,
    )

    notification = create_notification(
        db,
        user_id=reservation.user_id,
        type="reservation_created",
        title=tmpl["title"],
        body=tmpl["body"],
        data={
            "reservation_id": reservation.id,
            "restaurant_id": reservation.restaurant_id,
            "reservation_date": date_str,
            "reservation_time": time_str,
        },
    )

    try:
        if getattr(reservation, "user", None) and reservation.user.phone:
            from app.services.whatsapp_service import whatsapp_reservation_confirmed

            whatsapp_reservation_confirmed(
                reservation.user,
                reservation,
                reservation.restaurant,
                lang,
                db=db,
            )
    except Exception:
        logger.exception(
            "WhatsApp confirmation failed reservation_id=%s", reservation.id
        )

    try:
        if getattr(reservation, "user", None) and reservation.user.email:
            from app.services.email_service import (
                send_reservation_confirmation as send_email_confirmation,
            )

            send_email_confirmation(
                reservation.user,
                reservation,
                reservation.restaurant,
                email_language(lang),
            )
    except Exception:
        logger.exception("Email confirmation failed reservation_id=%s", reservation.id)

    try:
        if getattr(reservation, "user", None) and reservation.user.expo_push_token:
            _send_expo_push(
                reservation.user.expo_push_token,
                tmpl["title"],
                tmpl["body"],
                {
                    "reservation_id": reservation.id,
                    "restaurant_id": reservation.restaurant_id,
                    "reservation_date": date_str,
                    "reservation_time": time_str,
                },
            )
    except Exception:
        logger.exception("Push confirmation failed reservation_id=%s", reservation.id)

    return notification


def send_reservation_update(db: Session, reservation: Reservation) -> Notification:
    date_str, time_str, lang, restaurant_name = _reservation_ctx(reservation)
    tmpl = _t(
        "reservation_updated",
        lang,
        party_size=reservation.party_size,
        date=date_str,
        time=time_str,
        restaurant=restaurant_name,
    )

    notification = create_notification(
        db,
        user_id=reservation.user_id,
        type="reservation_updated",
        title=tmpl["title"],
        body=tmpl["body"],
        data={
            "reservation_id": reservation.id,
            "restaurant_id": reservation.restaurant_id,
            "reservation_date": date_str,
            "reservation_time": time_str,
        },
    )

    try:
        if getattr(reservation, "user", None) and reservation.user.email:
            from app.services.email_service import (
                send_reservation_update as send_email_update,
            )

            send_email_update(
                reservation.user,
                reservation,
                reservation.restaurant,
                email_language(lang),
            )
    except Exception:
        logger.exception(
            "Email reservation update failed reservation_id=%s", reservation.id
        )

    try:
        if getattr(reservation, "user", None) and reservation.user.expo_push_token:
            _send_expo_push(
                reservation.user.expo_push_token,
                tmpl["title"],
                tmpl["body"],
                {
                    "reservation_id": reservation.id,
                    "restaurant_id": reservation.restaurant_id,
                },
            )
    except Exception:
        logger.exception("Push update failed reservation_id=%s", reservation.id)

    return notification


def send_cancellation_notice(db: Session, reservation: Reservation) -> Notification:
    date_str, time_str, lang, restaurant_name = _reservation_ctx(reservation)
    tmpl = _t(
        "reservation_cancelled",
        lang,
        date=date_str,
        time=time_str,
        restaurant=restaurant_name,
    )

    notification = create_notification(
        db,
        user_id=reservation.user_id,
        type="reservation_cancelled",
        title=tmpl["title"],
        body=tmpl["body"],
        data={
            "reservation_id": reservation.id,
            "restaurant_id": reservation.restaurant_id,
        },
    )

    try:
        if getattr(reservation, "user", None) and reservation.user.phone:
            from app.services.whatsapp_service import whatsapp_reservation_cancelled

            whatsapp_reservation_cancelled(
                reservation.user,
                reservation,
                reservation.restaurant,
                lang,
                db=db,
            )
    except Exception:
        logger.exception(
            "WhatsApp cancellation failed reservation_id=%s", reservation.id
        )

    try:
        if getattr(reservation, "user", None) and reservation.user.email:
            from app.services.email_service import (
                send_reservation_cancellation as send_email_cancellation,
            )

            send_email_cancellation(
                reservation.user,
                reservation,
                reservation.restaurant,
                email_language(lang),
            )
    except Exception:
        logger.exception("Email cancellation failed reservation_id=%s", reservation.id)

    try:
        if getattr(reservation, "user", None) and reservation.user.expo_push_token:
            _send_expo_push(
                reservation.user.expo_push_token,
                tmpl["title"],
                tmpl["body"],
                {
                    "reservation_id": reservation.id,
                    "restaurant_id": reservation.restaurant_id,
                },
            )
    except Exception:
        logger.exception("Push cancellation failed reservation_id=%s", reservation.id)

    return notification


def send_reservation_reminder(db: Session, reservation: Reservation) -> Notification:
    date_str, time_str, lang, restaurant_name = _reservation_ctx(reservation)
    tmpl = _t(
        "reservation_reminder",
        lang,
        party_size=reservation.party_size,
        time=time_str,
        date=date_str,
        restaurant=restaurant_name,
    )

    notification = create_notification(
        db,
        user_id=reservation.user_id,
        type="reservation_reminder",
        title=tmpl["title"],
        body=tmpl["body"],
        data={
            "reservation_id": reservation.id,
            "restaurant_id": reservation.restaurant_id,
            "reservation_date": date_str,
            "reservation_time": time_str,
        },
    )

    # No WhatsApp: the diner did not start this conversation, so it would need a
    # Meta-approved template, and without one Twilio refuses the free text.
    try:
        if getattr(reservation, "user", None) and reservation.user.email:
            from app.services.email_service import email_reservation_reminder

            email_reservation_reminder(
                reservation.user,
                reservation,
                reservation.restaurant,
                email_language(lang),
            )
    except Exception:
        logger.exception("Email reminder failed reservation_id=%s", reservation.id)

    try:
        if getattr(reservation, "user", None) and reservation.user.expo_push_token:
            _send_expo_push(
                reservation.user.expo_push_token,
                tmpl["title"],
                tmpl["body"],
                {
                    "reservation_id": reservation.id,
                    "restaurant_id": reservation.restaurant_id,
                    "reservation_date": date_str,
                    "reservation_time": time_str,
                },
            )
    except Exception:
        logger.exception("Push reminder failed reservation_id=%s", reservation.id)

    return notification


def send_review_request_notification(
    db: Session, reservation: Reservation
) -> Notification:
    date_str, time_str, lang, restaurant_name = _reservation_ctx(reservation)

    if lang == "en":
        title = "How was your visit?"
        body = f"Tell us about your experience at {restaurant_name}."
    else:
        title = "¿Cómo fue tu visita?"
        body = f"Cuéntanos tu experiencia en {restaurant_name}."

    notification = create_notification(
        db,
        user_id=reservation.user_id,
        type="review_request",
        title=title,
        body=body,
        data={
            "reservation_id": reservation.id,
            "restaurant_id": reservation.restaurant_id,
        },
    )

    try:
        if getattr(reservation, "user", None) and reservation.user.email:
            from app.services.email_service import send_review_request

            send_review_request(
                reservation.user,
                reservation,
                reservation.restaurant,
                email_language(lang),
            )
    except Exception:
        logger.exception(
            "Review request email failed reservation_id=%s", reservation.id
        )

    return notification


def send_waitlist_notification(
    db: Session,
    entry: WaitlistEntry,
    restaurant_name: str,
    restaurant: "Restaurant | None" = None,
) -> Notification:
    lang = diner_language(
        getattr(entry, "user", None) and entry.user.preferred_language, restaurant
    )
    tmpl = _t(
        "waitlist_open", lang, restaurant=restaurant_name, party_size=entry.party_size
    )

    notification = create_notification(
        db,
        user_id=entry.user_id,
        type="waitlist_open",
        title=tmpl["title"],
        body=tmpl["body"],
        data={
            "waitlist_entry_id": entry.id,
            "restaurant_id": entry.restaurant_id,
            "party_size": entry.party_size,
        },
    )

    try:
        if getattr(entry, "user", None) and entry.user.email:
            from app.services.email_service import send_waitlist_slot_available

            send_waitlist_slot_available(entry.user, entry, restaurant, lang)
    except Exception:
        logger.exception("Waitlist email failed waitlist_entry_id=%s", entry.id)

    try:
        if getattr(entry, "user", None) and entry.user.expo_push_token:
            _send_expo_push(
                entry.user.expo_push_token,
                tmpl["title"],
                tmpl["body"],
                {"waitlist_entry_id": entry.id, "restaurant_id": entry.restaurant_id},
            )
    except Exception:
        logger.exception("Push waitlist failed waitlist_entry_id=%s", entry.id)

    return notification
