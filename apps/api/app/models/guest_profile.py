import json
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Date,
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


class GuestProfile(Base):
    __tablename__ = "guest_profiles"
    __table_args__ = (
        UniqueConstraint(
            "restaurant_id", "user_id", name="uq_guest_profile_restaurant_user"
        ),
        Index("ix_guest_profiles_restaurant_id", "restaurant_id"),
        Index("ix_guest_profiles_user_id", "user_id"),
        Index("ix_guest_profiles_restaurant_vip", "restaurant_id", "is_vip"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    # Aggregated stats — maintained by the app on reservation lifecycle events
    total_reservations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_visits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    no_show_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cancelled_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_covers: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_visit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_visit_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    # CRM fields — editable by restaurant staff
    is_vip: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    tags: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array string
    internal_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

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

    restaurant: Mapped["Restaurant"] = relationship(back_populates=None, lazy="select")  # noqa: F821
    user: Mapped["User"] = relationship(back_populates=None, lazy="select")  # noqa: F821

    def get_tags(self) -> list[str]:
        if not self.tags:
            return []
        try:
            return json.loads(self.tags)
        except (json.JSONDecodeError, TypeError):
            return []

    def set_tags(self, tag_list: list[str]) -> None:
        self.tags = json.dumps(tag_list)
