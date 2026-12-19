"""
Twilio WhatsApp webhook endpoint.

Receives inbound WhatsApp messages, validates the Twilio signature,
routes to the correct restaurant, and processes via the AI concierge.
"""

from __future__ import annotations

import logging
from types import SimpleNamespace

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.features import ai_configured
from app.core.twilio_signature import validate_twilio_signature
from app.deps import DbSession
from app.models.whatsapp import WhatsAppMessage, WhatsAppNumber
from app.models.restaurant import Restaurant
from app.services import no_ai_reply

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])


# Kept under the old private name: the delivery-status tests patch
# `webhooks_whatsapp._validate_twilio_signature`, and it is also what the rest
# of this module calls.
_validate_twilio_signature = validate_twilio_signature


def _process_message_background(
    restaurant_id: str,
    customer_phone: str,
    message_body: str,
    twilio_sid: str | None,
) -> None:
    """Background task: run the concierge pipeline with its own DB session."""
    db = SessionLocal()
    restaurant_phone: str | None = None
    diner_locale = settings.DEFAULT_LOCALE
    try:
        from app.services.concierge_service import process_inbound_message

        restaurant = db.get(Restaurant, restaurant_id)
        if not restaurant:
            logger.error("Restaurant %s not found in background task", restaurant_id)
            return

        # Captured before the call that can fail, so the fallback below can
        # still tell the diner how to reach the restaurant by phone.
        restaurant_phone = restaurant.phone
        diner_locale = restaurant.default_locale

        process_inbound_message(
            db=db,
            restaurant=restaurant,
            customer_phone=customer_phone,
            message_body=message_body,
            twilio_sid=twilio_sid,
        )
    except Exception:
        logger.exception("Concierge processing failed for %s", customer_phone)
        # The diner is mid-conversation with a restaurant and has no idea an AI
        # is involved. Logging alone leaves them on read.
        try:
            from app.services.whatsapp_service import whatsapp_concierge_unavailable

            whatsapp_concierge_unavailable(
                customer_phone,
                restaurant_phone,
                restaurant_id=restaurant_id,
                db=db,
                locale=diner_locale,
            )
        except Exception:
            # Never let the apology's own failure replace the logged cause of
            # the original one.
            logger.exception(
                "Could not deliver concierge fallback to %s", customer_phone
            )
    finally:
        db.close()


@router.post("/webhooks/whatsapp", status_code=status.HTTP_200_OK)
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Twilio WhatsApp webhook.
    1. Validate signature
    2. Parse From/To/Body
    3. Route To → restaurant via whatsapp_numbers
    4. Return empty TwiML immediately
    5. Process AI response in background
    """
    if not settings.CONCIERGE_ENABLED:
        return _twiml_response("")

    body = await request.body()

    # Validate Twilio signature
    if not _validate_twilio_signature(request, body):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    # Parse form data
    form = await request.form()
    from_number = str(form.get("From", "")).replace("whatsapp:", "")
    to_number = str(form.get("To", "")).replace("whatsapp:", "")
    message_body = str(form.get("Body", "")).strip()[:1000]
    twilio_sid = str(form.get("MessageSid", "")) or None

    if not from_number or not message_body:
        return _twiml_response("")

    # Route to restaurant
    db = SessionLocal()
    try:
        wa_number = (
            db.query(WhatsAppNumber)
            .filter(
                WhatsAppNumber.phone_number == to_number,
                WhatsAppNumber.is_active.is_(True),
            )
            .first()
        )
        if not wa_number:
            logger.warning("No restaurant found for WhatsApp number %s", to_number)
            return _twiml_response("")

        restaurant = db.get(Restaurant, wa_number.restaurant_id)
        if (
            not restaurant
            or not restaurant.is_active
            or not restaurant.whatsapp_enabled
        ):
            logger.warning(
                "Restaurant %s not active or WhatsApp not enabled",
                wa_number.restaurant_id,
            )
            return _twiml_response("")

        # Without the AI configured the diner gets one polite pointer to the
        # booking page per 24 h, not silence. `whatsapp_enabled` above is the
        # restaurant's own switch: it can turn the concierge off.
        no_ai_target = None
        if not ai_configured():
            logger.info(
                "AI not configured for restaurant %s; pointing the diner to the booking page",
                restaurant.id,
            )
            if no_ai_reply.should_reply(restaurant.id, from_number):
                # Plain values: the ORM object is dead once the session closes.
                no_ai_target = SimpleNamespace(
                    id=restaurant.id,
                    slug=restaurant.slug,
                    phone=restaurant.phone,
                    default_locale=restaurant.default_locale,
                )
            else:
                return _twiml_response("")

        restaurant_id = restaurant.id
        # Plain string: the session closes before the background reply runs.
        sender_number = wa_number.phone_number
    finally:
        db.close()

    if no_ai_target is not None:
        background_tasks.add_task(
            no_ai_reply.send, from_number, no_ai_target, sender=sender_number
        )
        return _twiml_response("")

    # Process in background — return TwiML immediately
    background_tasks.add_task(
        _process_message_background,
        restaurant_id=restaurant_id,
        customer_phone=from_number,
        message_body=message_body,
        twilio_sid=twilio_sid,
    )

    return _twiml_response("")


@router.post("/webhooks/whatsapp/status", status_code=status.HTTP_200_OK)
async def whatsapp_status_callback(request: Request, db: DbSession):
    """Twilio reports what became of a message we sent.

    This is the only place the real outcome ever arrives: `messages.create()`
    returns as soon as Twilio accepts the message, and WhatsApp can still
    refuse it afterwards. Recording it here is what lets the AI disclosure know
    whether the guest actually received it.

    Always answers 200, including for a SID we do not know: Twilio retries on
    anything else, and a status for another environment's message is not an
    error of ours.
    """
    body = await request.body()
    if not _validate_twilio_signature(request, body):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

    form = await request.form()
    sid = str(form.get("MessageSid", ""))
    delivery_status = str(form.get("MessageStatus", ""))
    error_code = str(form.get("ErrorCode", "")) or None
    if not sid or not delivery_status:
        return _twiml_response("")

    message = (
        db.query(WhatsAppMessage).filter(WhatsAppMessage.twilio_sid == sid).first()
    )
    if not message:
        logger.info("Status %s for unknown message sid=%s", delivery_status, sid)
        return _twiml_response("")

    message.delivery_status = delivery_status
    db.commit()
    if delivery_status in ("undelivered", "failed"):
        # Worth a line of its own: a reply the diner never saw, which the
        # concierge has no other way of noticing.
        logger.warning(
            "WhatsApp message not delivered sid=%s status=%s error=%s",
            sid,
            delivery_status,
            error_code,
        )

    return _twiml_response("")


def _twiml_response(body: str) -> Response:
    """Acknowledge Twilio with empty TwiML.

    Replies really do go out over the REST API rather than in this response,
    so the body stays empty — but the CONTENT TYPE still matters. Returning a
    dict made FastAPI serialise it as application/json, and Twilio logged
    error 12300 "Invalid Content-Type" against every single inbound message.

    Harmless to our own processing, which is why it could go unnoticed. Not
    harmless on the account: it marks every delivery as an error on the
    WhatsApp sender whose health Meta assesses. A webhook that reports a
    failure on every message it successfully handles should not exist.
    """
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>',
        media_type="text/xml",
    )
