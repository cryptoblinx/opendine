"""Call lifecycle and the monthly cap."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.restaurant import Restaurant
from app.models.voice_call import VoiceCall
from app.models.whatsapp import WhatsAppConversation

# 200 answered calls per restaurant per calendar month, assuming a 90-second
# call. A flat price with no ceiling is an open bet against the customer's own
# volume. Twilio bills ConversationRelay per minute (about $0.16 per call with
# ElevenLabs voices), so the cap keeps the cost per restaurant bounded.
MONTHLY_CALL_CAP = 200


def _month_start(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def calls_this_month(db: Session, restaurant_id: str) -> int:
    return (
        db.query(func.count(VoiceCall.id))
        .filter(
            VoiceCall.restaurant_id == restaurant_id,
            VoiceCall.started_at >= _month_start(),
        )
        .scalar()
        or 0
    )


def is_capped(db: Session, restaurant_id: str) -> bool:
    return calls_this_month(db, restaurant_id) >= MONTHLY_CALL_CAP


def start_call(
    db: Session,
    restaurant: Restaurant,
    conversation: WhatsAppConversation | None,
    call_sid: str,
) -> VoiceCall:
    """Record an answered call, or return the existing row for a retry.

    Twilio retries webhooks, and a retry must not burn a second call of the
    cap — hence the lookup before the insert, and the unique index behind it.
    """
    existing = db.query(VoiceCall).filter(VoiceCall.call_sid == call_sid).first()
    if existing:
        return existing

    call = VoiceCall(
        restaurant_id=restaurant.id,
        conversation_id=conversation.id if conversation else None,
        call_sid=call_sid,
        capped=is_capped(db, restaurant.id),
    )
    db.add(call)
    db.commit()
    return call


def finish_call(db: Session, call: VoiceCall, outcome: str) -> None:
    call.outcome = outcome
    call.ended_at = datetime.now(timezone.utc)
    db.commit()
