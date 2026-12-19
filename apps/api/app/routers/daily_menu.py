from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException

from app.core.timezone import restaurant_today
from app.deps import DbSession, get_current_takeaway_restaurant
from app.models.restaurant import Restaurant
from app.schemas.daily_menu import DailyMenuCreate, DailyMenuResponse
from app.services import daily_menu_service

router = APIRouter(prefix="/daily-menu", tags=["daily-menu"])

RestaurantOwner = Annotated[Restaurant, Depends(get_current_takeaway_restaurant)]


@router.post("", response_model=DailyMenuResponse, status_code=201)
def publish_menu(data: DailyMenuCreate, db: DbSession, restaurant: RestaurantOwner):
    return daily_menu_service.publish_menu(db, restaurant.id, data)


@router.get("/today", response_model=DailyMenuResponse)
def get_today_menu(db: DbSession, restaurant: RestaurantOwner):
    menu = daily_menu_service.get_active_menu(
        db, restaurant.id, restaurant_today(restaurant)
    )
    if not menu:
        raise HTTPException(status_code=404, detail="No menu published today")
    return menu


@router.get("/public/{slug}", response_model=DailyMenuResponse)
def get_public_menu(slug: str, db: DbSession):
    """Public endpoint — no auth. Used by the customer-facing page."""
    restaurant = db.query(Restaurant).filter(Restaurant.slug == slug).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    menu = daily_menu_service.get_active_menu(
        db, restaurant.id, restaurant_today(restaurant)
    )
    if not menu:
        raise HTTPException(status_code=404, detail="No menu today")
    return menu
