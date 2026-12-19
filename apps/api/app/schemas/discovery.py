from decimal import Decimal
from pydantic import BaseModel


class DiscoveryItemResponse(BaseModel):
    name: str
    price: Decimal
    photo_url: str | None


class DiscoveryRestaurantResponse(BaseModel):
    name: str
    slug: str
    city: str
    neighborhood: str | None
    cover_image_url: str | None
    dish_count: int
    dishes: list[DiscoveryItemResponse]
