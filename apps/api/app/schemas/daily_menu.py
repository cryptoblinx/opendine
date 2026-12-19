from datetime import date
from decimal import Decimal
from pydantic import BaseModel, Field


class DailyMenuItemCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(..., gt=0)
    photo_url: str | None = None
    portions_total: int = Field(..., gt=0)
    sort_order: int = 0


class DailyMenuItemResponse(BaseModel):
    id: str
    name: str
    description: str | None
    price: Decimal
    photo_url: str | None
    portions_total: int
    portions_remaining: int
    sort_order: int

    model_config = {"from_attributes": True}


class DailyMenuCreate(BaseModel):
    menu_date: date
    items: list[DailyMenuItemCreate] = Field(..., min_length=1)


class DailyMenuResponse(BaseModel):
    id: str
    restaurant_id: str
    menu_date: date
    is_active: bool
    items: list[DailyMenuItemResponse]

    model_config = {"from_attributes": True}
