from datetime import date
from typing import Optional
import re
from pydantic import BaseModel, field_validator


class AgentRestaurantInfo(BaseModel):
    id: str
    slug: str
    name: str
    description: Optional[str] = None
    city: str
    address: str
    cuisine_type: str
    price_range: int
    min_party_size: int
    max_party_size: int
    agent_bookings_enabled: bool


class AgentAvailabilitySlot(BaseModel):
    time: str
    available: bool
    tables_available: int


class AgentAvailabilityResponse(BaseModel):
    restaurant_id: str
    restaurant_name: str
    date: date
    party_size: int
    slots: list[AgentAvailabilitySlot]
    suggested_alternatives: list[str] = []


class AgentReservationCreate(BaseModel):
    date: date
    time: str  # "HH:MM"
    party_size: int
    guest_name: str
    guest_email: str
    guest_phone: str
    notes: Optional[str] = None

    @field_validator("time")
    @classmethod
    def validate_time_format(cls, v: str) -> str:
        if not re.match(r"^\d{2}:\d{2}$", v):
            raise ValueError("Time must be in HH:MM format")
        h, m = map(int, v.split(":"))
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError("Invalid time value")
        return v

    @field_validator("party_size")
    @classmethod
    def validate_party_size(cls, v: int) -> int:
        if v < 1 or v > 20:
            raise ValueError("Party size must be between 1 and 20")
        return v


class AgentReservationResponse(BaseModel):
    reservation_id: str
    confirmation_code: str
    status: str
    date: date
    time: str
    party_size: int
    restaurant_name: str
    restaurant_slug: str
    guest_info: str
    created_at: str
