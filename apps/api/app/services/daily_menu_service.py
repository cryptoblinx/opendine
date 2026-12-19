"""Daily menu publication and management service."""

from __future__ import annotations

from datetime import date
import logging

from sqlalchemy.orm import Session

from app.models.daily_menu import DailyMenu, DailyMenuItem
from app.schemas.daily_menu import DailyMenuCreate

logger = logging.getLogger(__name__)


def publish_menu(db: Session, restaurant_id: str, data: DailyMenuCreate) -> DailyMenu:
    """Publish a new daily menu for a restaurant.

    Deactivates any existing active menu for the same date.
    """
    existing = (
        db.query(DailyMenu)
        .filter(
            DailyMenu.restaurant_id == restaurant_id,
            DailyMenu.menu_date == data.menu_date,
            DailyMenu.is_active == True,
        )
        .first()
    )
    if existing:
        existing.is_active = False

    menu = DailyMenu(
        restaurant_id=restaurant_id,
        menu_date=data.menu_date,
        is_active=True,
    )
    db.add(menu)
    db.flush()

    for i, item_data in enumerate(data.items):
        item = DailyMenuItem(
            menu_id=menu.id,
            name=item_data.name,
            description=item_data.description,
            price=item_data.price,
            photo_url=item_data.photo_url,
            portions_total=item_data.portions_total,
            portions_remaining=item_data.portions_total,
            sort_order=item_data.sort_order if item_data.sort_order else i,
        )
        db.add(item)

    db.commit()
    db.refresh(menu)
    return menu


def get_active_menu(
    db: Session, restaurant_id: str, for_date: date
) -> DailyMenu | None:
    """Get the active menu for a restaurant on a specific date."""
    return (
        db.query(DailyMenu)
        .filter(
            DailyMenu.restaurant_id == restaurant_id,
            DailyMenu.menu_date == for_date,
            DailyMenu.is_active == True,
        )
        .first()
    )


def get_menu_by_id(db: Session, menu_id: str) -> DailyMenu | None:
    """Get a menu by ID."""
    return db.query(DailyMenu).filter(DailyMenu.id == menu_id).first()
