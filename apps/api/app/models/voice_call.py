"""One row per answered voice call.

Serves three jobs: the monthly cap, the outcome the WhatsApp summary reports,
and whether the phone converts better than the chat. No audio and no transcript
live here; the transcript is in whatsapp_messages, where the chat's already is.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

OUTCOMES = ("reservation", "message", "handoff", "abandoned", "error")


class VoiceCall(Base):
    __tablename__ = "voice_calls"
    __table_args__ = (
        UniqueConstraint("call_sid", name="uq_voice_calls_call_sid"),
        Index("ix_voice_calls_restaurant_started", "restaurant_id", "started_at"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("whatsapp_conversations.id", ondelete="SET NULL")
    )
    call_sid: Mapped[str] = mapped_column(String(64), nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    turns: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    outcome: Mapped[str | None] = mapped_column(String(20))
    # True if the restaurant was already past its monthly cap when this call
    # came in, so the message-only mode shows up in the numbers afterwards.
    capped: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
