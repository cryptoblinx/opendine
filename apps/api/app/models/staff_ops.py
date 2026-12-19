import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class StaffShift(Base):
    __tablename__ = "staff_shifts"
    __table_args__ = (
        CheckConstraint(
            "scheduled_end_at > scheduled_start_at", name="ck_staff_shift_time_range"
        ),
        Index(
            "ix_staff_shifts_restaurant_start", "restaurant_id", "scheduled_start_at"
        ),
        Index("ix_staff_shifts_staff_start", "staff_id", "scheduled_start_at"),
        Index("ix_staff_shifts_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    staff_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurant_staff.id", ondelete="CASCADE"),
        nullable=False,
    )
    scheduled_start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    scheduled_end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    actual_clock_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    actual_clock_out_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="scheduled", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overtime_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    overtime_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    created_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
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

    restaurant: Mapped["Restaurant"] = relationship(back_populates="staff_shifts")  # noqa: F821
    staff_member: Mapped["RestaurantStaff"] = relationship(back_populates="shifts")  # noqa: F821
    created_by: Mapped["User"] = relationship()  # noqa: F821
    clock_events: Mapped[list["StaffClockEvent"]] = relationship(back_populates="shift")  # noqa: F821
    corrections: Mapped[list["StaffShiftCorrection"]] = relationship(
        back_populates="shift"
    )


class StaffClockEvent(Base):
    __tablename__ = "staff_clock_events"
    __table_args__ = (
        Index("ix_staff_clock_events_staff_occurred", "staff_id", "occurred_at"),
        Index(
            "ix_staff_clock_events_restaurant_occurred", "restaurant_id", "occurred_at"
        ),
        Index("ix_staff_clock_events_shift_id", "shift_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    staff_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurant_staff.id", ondelete="CASCADE"),
        nullable=False,
    )
    shift_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("staff_shifts.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    actor_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(20), default="dashboard", nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship(back_populates="staff_clock_events")  # noqa: F821
    staff_member: Mapped["RestaurantStaff"] = relationship(
        back_populates="clock_events"
    )  # noqa: F821
    shift: Mapped["StaffShift | None"] = relationship(back_populates="clock_events")
    actor_user: Mapped["User"] = relationship()  # noqa: F821


class StaffShiftCorrection(Base):
    __tablename__ = "staff_shift_corrections"
    __table_args__ = (
        Index("ix_shift_corrections_shift_id", "shift_id"),
        Index("ix_shift_corrections_staff_id", "staff_id"),
        Index("ix_shift_corrections_status", "status"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    shift_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("staff_shifts.id", ondelete="CASCADE"), nullable=False
    )
    staff_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurant_staff.id", ondelete="CASCADE"),
        nullable=False,
    )
    proposed_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(50), nullable=False)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship()  # noqa: F821
    shift: Mapped["StaffShift"] = relationship(back_populates="corrections")
    staff_member: Mapped["RestaurantStaff"] = relationship(back_populates="corrections")  # noqa: F821
    proposed_by: Mapped["User"] = relationship()  # noqa: F821


class LaborInspectionToken(Base):
    __tablename__ = "labor_inspection_tokens"
    __table_args__ = (
        Index("ix_inspection_tokens_restaurant_id", "restaurant_id"),
        UniqueConstraint("token_hash", name="uq_inspection_token_hash"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    restaurant: Mapped["Restaurant"] = relationship()  # noqa: F821
