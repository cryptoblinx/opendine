"""Public discovery: return all takeaway restaurants with an active menu today."""

from __future__ import annotations

from sqlalchemy.orm import Session, joinedload

from app.core.timezone import default_today
from app.models.daily_menu import DailyMenu
from app.models.restaurant import Restaurant
from app.schemas.discovery import DiscoveryItemResponse, DiscoveryRestaurantResponse


def get_discovery(
    db: Session,
    city: str | None = None,
    neighborhood: str | None = None,
) -> list[DiscoveryRestaurantResponse]:
    """Return restaurants with an active daily menu today, optionally filtered."""
    query = (
        db.query(DailyMenu)
        .join(Restaurant, DailyMenu.restaurant_id == Restaurant.id)
        .options(
            joinedload(DailyMenu.restaurant),
            joinedload(DailyMenu.items),
        )
        .filter(
            DailyMenu.menu_date == default_today(),
            DailyMenu.is_active == True,
            Restaurant.restaurant_type == "takeaway",
            Restaurant.is_active == True,
            Restaurant.approval_status == "approved",
        )
    )
    if city:
        query = query.filter(Restaurant.city.ilike(f"%{city}%"))
    if neighborhood:
        query = query.filter(Restaurant.neighborhood.ilike(f"%{neighborhood}%"))

    menus = query.all()
    results = []
    for menu in menus:
        r = menu.restaurant
        items_sorted = sorted(menu.items, key=lambda x: x.sort_order)
        results.append(
            DiscoveryRestaurantResponse(
                name=r.name,
                slug=r.slug,
                city=r.city,
                neighborhood=r.neighborhood,
                cover_image_url=r.cover_image_url,
                dish_count=len(menu.items),
                dishes=[
                    DiscoveryItemResponse(
                        name=item.name,
                        price=item.price,
                        photo_url=item.photo_url,
                    )
                    for item in items_sorted[:3]
                ],
            )
        )
    return results
