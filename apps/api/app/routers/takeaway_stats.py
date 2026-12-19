"""Takeaway order statistics endpoint."""

from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.timezone import default_today
from app.deps import CurrentUser, DbSession
from app.models.restaurant import Restaurant
from app.models.takeaway_order import TakeawayOrder, TakeawayOrderItem

router = APIRouter(prefix="/orders", tags=["takeaway-stats"])


class DailyRevenue(BaseModel):
    date: str
    revenue: str
    orders: int


class TopDish(BaseModel):
    name: str
    count: int
    pct: int


class StatsResponse(BaseModel):
    order_count: int
    revenue: str
    avg_ticket: str
    top_dishes: list[TopDish]
    daily_revenue: list[DailyRevenue]


def _get_takeaway_restaurant(current_user: CurrentUser, db: Session) -> Restaurant:
    restaurant = (
        db.query(Restaurant)
        .filter(
            Restaurant.owner_id == current_user.id,
            Restaurant.restaurant_type == "takeaway",
            Restaurant.is_active == True,
        )
        .first()
    )
    if not restaurant:
        raise HTTPException(status_code=404, detail="No Takeaway restaurant found")
    return restaurant


_MAX_DAYS = 366


@router.get("/stats", response_model=StatsResponse)
def order_stats(
    current_user: CurrentUser,
    db: DbSession,
    from_date: Optional[date] = Query(None, alias="from"),
    to_date: Optional[date] = Query(None, alias="to"),
):
    restaurant = _get_takeaway_restaurant(current_user, db)

    today = default_today()  # the instance's "today", not UTC
    if from_date is None:
        from_date = today
    if to_date is None:
        to_date = today

    if (to_date - from_date).days > _MAX_DAYS:
        raise HTTPException(
            status_code=400, detail=f"Date range cannot exceed {_MAX_DAYS} days"
        )

    from_dt = datetime.combine(from_date, datetime.min.time()).replace(
        tzinfo=timezone.utc
    )
    to_dt = datetime.combine(to_date, datetime.max.time()).replace(tzinfo=timezone.utc)

    orders = (
        db.query(TakeawayOrder)
        .filter(
            TakeawayOrder.restaurant_id == restaurant.id,
            TakeawayOrder.created_at >= from_dt,
            TakeawayOrder.created_at <= to_dt,
        )
        .all()
    )

    order_count = len(orders)
    revenue = sum(
        (o.total_price if o.total_price is not None else Decimal("0")) for o in orders
    )
    avg_ticket = (revenue / order_count) if order_count > 0 else Decimal("0")

    top_dishes = _get_top_dishes(db, restaurant.id, from_dt, to_dt)
    daily_revenue = _get_daily_revenue(
        db, restaurant.id, from_date, to_date, from_dt, to_dt
    )

    return StatsResponse(
        order_count=order_count,
        revenue=f"{revenue:.2f}",
        avg_ticket=f"{avg_ticket:.2f}",
        top_dishes=top_dishes,
        daily_revenue=daily_revenue,
    )


def _get_top_dishes(
    db: Session,
    restaurant_id: str,
    from_dt: datetime,
    to_dt: datetime,
) -> list[TopDish]:
    rows = (
        db.query(TakeawayOrderItem.name, func.count(TakeawayOrderItem.id).label("cnt"))
        .join(TakeawayOrder, TakeawayOrderItem.order_id == TakeawayOrder.id)
        .filter(
            TakeawayOrder.restaurant_id == restaurant_id,
            TakeawayOrder.created_at >= from_dt,
            TakeawayOrder.created_at <= to_dt,
        )
        .group_by(TakeawayOrderItem.name)
        .order_by(func.count(TakeawayOrderItem.id).desc())
        .limit(5)
        .all()
    )
    # Use total items as denominator so percentages don't exceed 100%
    total_items = sum(row.cnt for row in rows)
    return [
        TopDish(
            name=row.name,
            count=row.cnt,
            pct=round((row.cnt / total_items) * 100) if total_items > 0 else 0,
        )
        for row in rows
    ]


def _get_daily_revenue(
    db: Session,
    restaurant_id: str,
    from_date: date,
    to_date: date,
    from_dt: datetime,
    to_dt: datetime,
) -> list[DailyRevenue]:
    # Single query grouped by date — avoids N+1 per-day queries
    rows = (
        db.query(
            func.date(TakeawayOrder.created_at).label("day"),
            func.count(TakeawayOrder.id).label("cnt"),
            func.sum(TakeawayOrder.total_price).label("rev"),
        )
        .filter(
            TakeawayOrder.restaurant_id == restaurant_id,
            TakeawayOrder.created_at >= from_dt,
            TakeawayOrder.created_at <= to_dt,
        )
        .group_by(func.date(TakeawayOrder.created_at))
        .all()
    )
    # Index by date string for O(1) lookup
    by_day = {
        str(row.day): (
            row.cnt,
            Decimal(str(row.rev)) if row.rev is not None else Decimal("0"),
        )
        for row in rows
    }

    result = []
    days = (to_date - from_date).days + 1
    for i in range(days):
        day = from_date + timedelta(days=i)
        cnt, rev = by_day.get(day.isoformat(), (0, Decimal("0")))
        result.append(
            DailyRevenue(date=day.isoformat(), revenue=f"{rev:.2f}", orders=cnt)
        )
    return result
