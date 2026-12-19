import uuid
from datetime import datetime, timezone
from sqlalchemy import event, String, Enum as SAEnum, DateTime, Boolean, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm.base import NEVER_SET, NO_VALUE
from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50))
    phone_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phone_code_sends: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    phone_code_window_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    role: Mapped[str] = mapped_column(
        SAEnum(
            "diner",
            "restaurant_admin",
            "restaurant_staff",
            "platform_admin",
            name="user_role",
        ),
        nullable=False,
        default="diner",
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    preferred_language: Mapped[str] = mapped_column(String(5), default="en")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    expo_push_token: Mapped[str | None] = mapped_column(String(255))
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Only web guests' rows use it: the email the guest typed when booking
    # without an account (app/core/guest.py). Accounts use `email`.
    contact_email: Mapped[str | None] = mapped_column(String(255))
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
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
    reservations: Mapped[list["Reservation"]] = relationship(back_populates="user")  # noqa: F821
    waitlist_entries: Mapped[list["WaitlistEntry"]] = relationship(  # noqa: F821
        back_populates="user"
    )
    reviews: Mapped[list["Review"]] = relationship(back_populates="user")  # noqa: F821
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user")  # noqa: F821
    owned_restaurants: Mapped[list["Restaurant"]] = relationship(back_populates="owner")  # noqa: F821


@event.listens_for(User.phone, "set", active_history=True)
def _clear_phone_verification(target, value, oldvalue, initiator):
    """A verified phone stops being verified the moment it changes, on any path."""
    if oldvalue is NO_VALUE or oldvalue is NEVER_SET or oldvalue == value:
        return
    target.phone_verified_at = None
    # A session that loaded the account before someone verified it already holds
    # None here, so SQLAlchemy would leave the column out of the UPDATE and the
    # new number would keep that verification. Always write the NULL.
    flag_modified(target, "phone_verified_at")
