import uuid
from datetime import datetime, date, timezone
from sqlalchemy import (
    String,
    Integer,
    Date,
    Text,
    ForeignKey,
    Enum as SAEnum,
    DateTime,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class WaitlistEntry(Base):
    __tablename__ = "waitlist_entries"
    __table_args__ = (
        Index("ix_waitlist_restaurant_id", "restaurant_id"),
        Index("ix_waitlist_user_id", "user_id"),
        Index("ix_waitlist_date", "requested_date"),
        Index("ix_waitlist_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    requested_date: Mapped[date] = mapped_column(Date, nullable=False)
    requested_time: Mapped[str] = mapped_column(String(5), nullable=False)  # "HH:MM"
    party_size: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        SAEnum(
            "waiting",
            "notified",
            "confirmed",
            "cancelled",
            "expired",
            name="waitlist_status",
        ),
        nullable=False,
        default="waiting",
    )
    notes: Mapped[str | None] = mapped_column(Text)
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

    restaurant: Mapped["Restaurant"] = relationship(back_populates="waitlist_entries")  # noqa: F821
    user: Mapped["User"] = relationship(back_populates="waitlist_entries")  # noqa: F821
