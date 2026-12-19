import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Integer,
    Boolean,
    ForeignKey,
    Enum as SAEnum,
    DateTime,
    Index,
    Float,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class Table(Base):
    __tablename__ = "tables"
    __table_args__ = (Index("ix_tables_restaurant_id", "restaurant_id"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    min_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    max_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    zone: Mapped[str | None] = mapped_column(
        SAEnum(
            "indoor", "outdoor", "terrace", "bar", "private", "other", name="table_zone"
        )
    )
    pos_x: Mapped[float | None] = mapped_column(Float, nullable=True)
    pos_y: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_combinable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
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

    restaurant: Mapped["Restaurant"] = relationship(back_populates="tables")  # noqa: F821
    reservations: Mapped[list["Reservation"]] = relationship(back_populates="table")  # noqa: F821
    sessions: Mapped[list["TableSession"]] = relationship(
        back_populates="table", cascade="all, delete-orphan"
    )  # noqa: F821
    server_assignments: Mapped[list["TableServerAssignment"]] = relationship(
        back_populates="table", cascade="all, delete-orphan"
    )  # noqa: F821
