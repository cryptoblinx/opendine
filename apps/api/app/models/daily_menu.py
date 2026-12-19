import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    ForeignKey,
    Date,
    DateTime,
    Index,
    Numeric,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class DailyMenu(Base):
    __tablename__ = "daily_menus"
    __table_args__ = (
        Index("ix_daily_menus_restaurant_date", "restaurant_id", "menu_date"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    menu_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    restaurant: Mapped["Restaurant"] = relationship(
        "Restaurant", back_populates="daily_menus"
    )
    items: Mapped[list["DailyMenuItem"]] = relationship(
        "DailyMenuItem", back_populates="menu", cascade="all, delete-orphan"
    )
    orders: Mapped[list["TakeawayOrder"]] = relationship(
        "TakeawayOrder", back_populates="menu"
    )


class DailyMenuItem(Base):
    __tablename__ = "daily_menu_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    menu_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("daily_menus.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    photo_url: Mapped[str | None] = mapped_column(Text)
    portions_total: Mapped[int] = mapped_column(Integer, nullable=False)
    portions_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    menu: Mapped["DailyMenu"] = relationship("DailyMenu", back_populates="items")
    order_items: Mapped[list["TakeawayOrderItem"]] = relationship(
        "TakeawayOrderItem", back_populates="menu_item"
    )
