from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class GroupCreate(BaseModel):
    name: str
    slug: str
    description: Optional[str] = None
    logo_url: Optional[str] = None


class GroupUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    logo_url: Optional[str] = None
    is_active: Optional[bool] = None


class GroupRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    owner_id: str
    name: str
    slug: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class GroupAlternative(BaseModel):
    """A sibling restaurant with available slots."""

    restaurant_id: str
    restaurant_name: str
    restaurant_slug: str
    address: str
    cover_image_url: Optional[str] = None
    available_slots: list[str]  # ["21:00", "21:30"]
    next_available: Optional[str] = None  # first slot


class GroupAlternativesResponse(BaseModel):
    group_id: str
    group_name: str
    alternatives: list[GroupAlternative]
