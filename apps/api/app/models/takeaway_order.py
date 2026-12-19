import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    String,
    Text,
    Integer,
    ForeignKey,
    DateTime,
    Enum as SAEnum,
    Numeric,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base


class TakeawayOrder(Base):
    __tablename__ = "takeaway_orders"
    __table_args__ = (
        # The live orders dashboard lists orders by restaurant (and day via
        # the menu join). Postgres does not auto-index FK columns.
        Index("ix_takeaway_orders_restaurant_id", "restaurant_id"),
        Index("ix_takeaway_orders_menu_id", "menu_id"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    menu_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("daily_menus.id", ondelete="CASCADE"), nullable=False
    )
    restaurant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("restaurants.id", ondelete="CASCADE"), nullable=False
    )
    order_number: Mapped[str] = mapped_column(String(10), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_phone: Mapped[str | None] = mapped_column(String(20))
    pickup_time: Mapped[str | None] = mapped_column(String(5))
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        SAEnum(
            "pending", "ready", "picked_up", "cancelled", name="takeaway_order_status"
        ),
        default="pending",
    )
    notes: Mapped[str | None] = mapped_column(Text)
    # on_pickup — the diner pays the restaurant in person when collecting the
    #             order. Deliberately NOT `paid`: the restaurant must know it
    #             still has to charge. Online payment is not part of this API.
    # paid      — the restaurant marked the money as collected.
    payment_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="on_pickup"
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

    menu: Mapped["DailyMenu"] = relationship("DailyMenu", back_populates="orders")
    items: Mapped[list["TakeawayOrderItem"]] = relationship(
        "TakeawayOrderItem", back_populates="order", cascade="all, delete-orphan"
    )


class TakeawayOrderItem(Base):
    __tablename__ = "takeaway_order_items"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    order_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("takeaway_orders.id", ondelete="CASCADE"), nullable=False
    )
    menu_item_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("daily_menu_items.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    order: Mapped["TakeawayOrder"] = relationship(
        "TakeawayOrder", back_populates="items"
    )
    menu_item: Mapped["DailyMenuItem"] = relationship(
        "DailyMenuItem", back_populates="order_items"
    )
