import uuid
from datetime import datetime, date, time, timezone
from sqlalchemy import (
    String,
    Integer,
    Date,
    Time,
    Text,
    ForeignKey,
    Enum as SAEnum,
    DateTime,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (
        Index("ix_reservations_restaurant_id", "restaurant_id"),
        Index("ix_reservations_user_id", "user_id"),
        Index("ix_reservations_date", "reservation_date"),
        Index("ix_reservations_restaurant_date", "restaurant_id", "reservation_date"),
        Index(
            "ix_reservations_restaurant_date_start",
            "restaurant_id",
            "reservation_date",
            "reservation_start",
        ),
        Index(
            "ix_reservations_restaurant_date_end",
            "restaurant_id",
            "reservation_date",
            "reservation_end",
        ),
        Index("ix_reservations_table_id", "table_id"),
        Index("ix_reservations_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    table_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("tables.id"))
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    reservation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reservation_start: Mapped[time] = mapped_column(Time, nullable=False)
    reservation_end: Mapped[time] = mapped_column(Time, nullable=False)
    status: Mapped[str] = mapped_column(
        SAEnum(
            "pending",
            "confirmed",
            "cancelled",
            "completed",
            "no_show",
            name="reservation_status",
        ),
        nullable=False,
        default="confirmed",
    )
    notes: Mapped[str | None] = mapped_column(Text)
    special_requests: Mapped[str | None] = mapped_column(Text)
    # Set just before the day-before reminder goes out (reminder_jobs), so it
    # is never sent twice. Migration 047.
    reminder_sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # The zone the diner asked for, when the restaurant lets them choose.
    requested_zone: Mapped[str | None] = mapped_column(String(16), nullable=True)
    source: Mapped[str] = mapped_column(
        SAEnum(
            "app",
            "web",
            "phone",
            "walk_in",
            "staff",
            "whatsapp",
            "agent",
            # "phone" is a human answering and typing it in; "voice" is the
            # concierge answering the call itself. Kept apart on purpose:
            # collapsing them hides whether the phone converts better.
            "voice",
            name="reservation_source",
        ),
        nullable=False,
        default="app",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship(back_populates="reservations")  # noqa: F821
    user: Mapped["User"] = relationship(back_populates="reservations")  # noqa: F821
    table: Mapped["Table | None"] = relationship(back_populates="reservations")  # noqa: F821
