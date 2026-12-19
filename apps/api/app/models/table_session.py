import uuid
from datetime import date, datetime, time, timezone

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class TableSession(Base):
    __tablename__ = "table_sessions"
    __table_args__ = (
        Index("ix_table_sessions_restaurant_date", "restaurant_id", "session_date"),
        Index("ix_table_sessions_table_date", "table_id", "session_date"),
        Index("ix_table_sessions_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    table_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tables.id", ondelete="CASCADE"), nullable=False
    )
    reservation_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("reservations.id", ondelete="SET NULL"), nullable=True
    )
    session_date: Mapped[date] = mapped_column(Date, nullable=False)
    session_start: Mapped[time] = mapped_column(Time, nullable=False)
    session_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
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

    restaurant: Mapped["Restaurant"] = relationship(back_populates="table_sessions")  # noqa: F821
    table: Mapped["Table"] = relationship(back_populates="sessions")  # noqa: F821
    reservation: Mapped["Reservation | None"] = relationship()  # noqa: F821
