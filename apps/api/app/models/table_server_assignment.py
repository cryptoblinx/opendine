import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class TableServerAssignment(Base):
    __tablename__ = "table_server_assignments"
    __table_args__ = (
        CheckConstraint(
            "service IN ('lunch', 'dinner', 'all')",
            name="ck_table_server_assignments_service",
        ),
        UniqueConstraint(
            "restaurant_id",
            "table_id",
            "assignment_date",
            "service",
            name="uq_table_server_assignment_scope",
        ),
        Index(
            "ix_table_server_assignments_restaurant_date_service",
            "restaurant_id",
            "assignment_date",
            "service",
        ),
        Index("ix_table_server_assignments_table_date", "table_id", "assignment_date"),
        Index("ix_table_server_assignments_staff_date", "staff_id", "assignment_date"),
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
    staff_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("restaurant_staff.id", ondelete="CASCADE"),
        nullable=False,
    )
    assignment_date: Mapped[date] = mapped_column(Date, nullable=False)
    service: Mapped[str] = mapped_column(String(20), nullable=False, default="all")
    # "auto": the app split the tables among the waiters on shift; "manual": set
    # by hand on the host board. The app only replaces its own rows.
    source: Mapped[str] = mapped_column(
        String(10), nullable=False, default="manual", server_default="manual"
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

    restaurant: Mapped["Restaurant"] = relationship(
        back_populates="table_server_assignments"
    )  # noqa: F821
    table: Mapped["Table"] = relationship(back_populates="server_assignments")  # noqa: F821
    staff_member: Mapped["RestaurantStaff"] = relationship(  # noqa: F821
        back_populates="table_assignments"
    )
