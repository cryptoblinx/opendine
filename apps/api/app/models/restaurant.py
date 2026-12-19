import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String,
    Text,
    Integer,
    Float,
    Boolean,
    ForeignKey,
    Enum as SAEnum,
    DateTime,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.config import settings
from app.core.database import Base


class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (
        Index("ix_restaurants_city", "city"),
        Index("ix_restaurants_approval_status", "approval_status"),
        Index("ix_restaurants_slug", "slug"),
        Index("ix_restaurants_neighborhood", "neighborhood"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False, index=True
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    cuisine_type: Mapped[str] = mapped_column(
        SAEnum(
            "spanish",
            "mediterranean",
            "seafood",
            "meat",
            "tapas",
            "modern",
            "japanese",
            "italian",
            "mexican",
            "indian",
            "french",
            "vegetarian",
            "fusion",
            "other",
            name="cuisine_type",
        ),
        nullable=False,
        default="other",
    )
    price_range: Mapped[int] = mapped_column(Integer, nullable=False, default=2)  # 1–4
    address: Mapped[str] = mapped_column(String(500), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    neighborhood: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str] = mapped_column(
        String(50), default=lambda: settings.DEFAULT_COUNTRY, nullable=False
    )
    # The business's tax id, normalised (uppercase, no spaces or separators).
    # Optional. For a sole trader it can be a personal id number, so it is
    # returned only through RestaurantPrivateRead, never a public schema.
    tax_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Local settings. New rows take the instance defaults from settings
    # (DEFAULT_TIMEZONE, DEFAULT_CURRENCY, DEFAULT_LOCALE).
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=lambda: settings.DEFAULT_TIMEZONE,
    )
    currency: Mapped[str] = mapped_column(
        String(3), nullable=False, default=lambda: settings.DEFAULT_CURRENCY
    )
    default_locale: Mapped[str] = mapped_column(
        String(8), nullable=False, default=lambda: settings.DEFAULT_LOCALE
    )
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    phone: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(255))
    website: Mapped[str | None] = mapped_column(String(500))
    cover_image_url: Mapped[str | None] = mapped_column(String(500))
    reservation_policy: Mapped[str | None] = mapped_column(Text)
    cancellation_policy: Mapped[str | None] = mapped_column(Text)
    # Dining duration overrides (minutes) — 0 means use platform defaults
    duration_1_2: Mapped[int] = mapped_column(Integer, default=90)
    duration_3_4: Mapped[int] = mapped_column(Integer, default=120)
    duration_5_plus: Mapped[int] = mapped_column(Integer, default=150)
    slot_interval_minutes: Mapped[int] = mapped_column(
        Integer, default=15, nullable=False
    )
    approval_status: Mapped[str] = mapped_column(
        SAEnum("pending", "approved", "rejected", "suspended", name="approval_status"),
        nullable=False,
        default="pending",
    )
    restaurant_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="reservations"
    )
    whatsapp_enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    agent_bookings_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    # The diner may choose a zone (terrace, inside...) when booking. Off by
    # default: the restaurant decides whether to offer it.
    diner_zone_choice: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    @property
    def diner_zones(self) -> list[str]:
        """Zones a diner may pick: those of the active tables, when offered."""
        if not self.diner_zone_choice:
            return []
        return sorted({t.zone for t in self.tables if t.is_active and t.zone})

    whatsapp_greeting: Mapped[str | None] = mapped_column(Text)
    whatsapp_claude_branding: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    group_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("restaurant_groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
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

    # relationships
    owner: Mapped["User"] = relationship(back_populates="owned_restaurants")  # noqa: F821
    tables: Mapped[list["Table"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    hours: Mapped[list["RestaurantHours"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    images: Mapped[list["RestaurantImage"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    staff: Mapped[list["RestaurantStaff"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    staff_shifts: Mapped[list["StaffShift"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    staff_clock_events: Mapped[list["StaffClockEvent"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="restaurant"
    )  # noqa: F821
    table_sessions: Mapped[list["TableSession"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    table_server_assignments: Mapped[list["TableServerAssignment"]] = relationship(
        back_populates="restaurant", cascade="all, delete-orphan"
    )  # noqa: F821
    waitlist_entries: Mapped[list["WaitlistEntry"]] = relationship(
        back_populates="restaurant"
    )  # noqa: F821
    reviews: Mapped[list["Review"]] = relationship(back_populates="restaurant")  # noqa: F821
    group: Mapped["RestaurantGroup | None"] = relationship(  # noqa: F821
        back_populates="restaurants"
    )
    daily_menus: Mapped[list["DailyMenu"]] = relationship(  # noqa: F821
        back_populates="restaurant", cascade="all, delete-orphan"
    )


class RestaurantHours(Base):
    __tablename__ = "restaurant_hours"
    __table_args__ = (Index("ix_restaurant_hours_restaurant_id", "restaurant_id"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    day_of_week: Mapped[int] = mapped_column(
        Integer, nullable=False
    )  # 0=Monday, 6=Sunday
    opens_at: Mapped[str | None] = mapped_column(String(5))  # "HH:MM"
    closes_at: Mapped[str | None] = mapped_column(String(5))  # "HH:MM"
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    restaurant: Mapped["Restaurant"] = relationship(back_populates="hours")


class RestaurantImage(Base):
    __tablename__ = "restaurant_images"
    __table_args__ = (Index("ix_restaurant_images_restaurant_id", "restaurant_id"),)

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    alt_text: Mapped[str | None] = mapped_column(String(255))
    is_cover: Mapped[bool] = mapped_column(Boolean, default=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship(back_populates="images")


class RestaurantStaff(Base):
    __tablename__ = "restaurant_staff"
    __table_args__ = (
        UniqueConstraint("restaurant_id", "user_id", name="uq_restaurant_staff"),
        Index("ix_restaurant_staff_restaurant_id", "restaurant_id"),
        Index("ix_restaurant_staff_user_id", "user_id"),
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
    role: Mapped[str] = mapped_column(
        String(50), default="staff"
    )  # manager, staff, host
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    pin_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Wrong PINs in a row, and until when the PIN is locked after too many.
    pin_failed_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pin_locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship(back_populates="staff")
    user: Mapped["User"] = relationship()  # noqa: F821
    shifts: Mapped[list["StaffShift"]] = relationship(
        back_populates="staff_member", cascade="all, delete-orphan"
    )  # noqa: F821
    clock_events: Mapped[list["StaffClockEvent"]] = relationship(
        back_populates="staff_member", cascade="all, delete-orphan"
    )  # noqa: F821
    table_assignments: Mapped[list["TableServerAssignment"]] = relationship(
        back_populates="staff_member", cascade="all, delete-orphan"
    )  # noqa: F821
    corrections: Mapped[list["StaffShiftCorrection"]] = relationship(
        back_populates="staff_member"
    )  # noqa: F821
