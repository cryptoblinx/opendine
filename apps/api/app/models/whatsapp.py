"""WhatsApp concierge models — phone numbers, conversations, messages."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class WhatsAppNumber(Base):
    __tablename__ = "whatsapp_numbers"
    __table_args__ = (
        UniqueConstraint("restaurant_id", name="uq_whatsapp_numbers_restaurant"),
        UniqueConstraint("phone_number", name="uq_whatsapp_numbers_phone"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
    )
    phone_number: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship()  # noqa: F821


class WhatsAppConversation(Base):
    __tablename__ = "whatsapp_conversations"
    __table_args__ = (
        Index(
            "ix_wa_conversations_restaurant_phone", "restaurant_id", "customer_phone"
        ),
        Index("ix_wa_conversations_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurants.id", ondelete="CASCADE"),
        nullable=False,
    )
    customer_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
    )
    reservation_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("reservations.id", ondelete="SET NULL"),
    )
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    language: Mapped[str] = mapped_column(String(5), default="en", nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    last_message_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    metadata_json: Mapped[str | None] = mapped_column(Text)

    restaurant: Mapped["Restaurant"] = relationship()  # noqa: F821
    user: Mapped["User | None"] = relationship()  # noqa: F821
    messages: Mapped[list["WhatsAppMessage"]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="WhatsAppMessage.created_at",
    )


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        Index("ix_wa_messages_conversation_created", "conversation_id", "created_at"),
        UniqueConstraint("twilio_sid", name="uq_whatsapp_messages_twilio_sid"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    conversation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("whatsapp_conversations.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # customer, assistant, system, tool
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tool_name: Mapped[str | None] = mapped_column(String(100))
    tool_input: Mapped[str | None] = mapped_column(Text)  # JSON string
    tool_result: Mapped[str | None] = mapped_column(Text)  # JSON string
    # "chat" or "voice". voice_calls.conversation_id alone cannot tell the
    # channels apart once a call leaves a transcript in this table: a voice row
    # is otherwise indistinguishable from a typed one, and has no twilio_sid or
    # delivery_status to go by. NULL means a row written before this column
    # existed, which is always chat.
    channel: Mapped[str | None] = mapped_column(String(10))
    twilio_sid: Mapped[str | None] = mapped_column(String(50))
    # What Twilio last reported for this message: queued, sent, delivered,
    # read, undelivered, failed. NULL until the status callback arrives —
    # and that distinction matters: `messages.create()` only means Twilio
    # accepted the message, never that WhatsApp handed it to the guest.
    delivery_status: Mapped[str | None] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    conversation: Mapped["WhatsAppConversation"] = relationship(
        back_populates="messages"
    )
