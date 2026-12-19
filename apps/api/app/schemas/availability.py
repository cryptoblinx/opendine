from datetime import date
from pydantic import BaseModel
from app.schemas.group import GroupAlternative


class AvailabilityRequest(BaseModel):
    restaurant_id: str
    date: date
    party_size: int


class AvailabilitySlot(BaseModel):
    time: str  # "HH:MM"
    available: bool
    tables_available: int


class AvailabilityResponse(BaseModel):
    restaurant_id: str
    date: date
    party_size: int
    slots: list[AvailabilitySlot]
    suggested_alternatives: list[str] = []
    group_alternatives: list[GroupAlternative] = []
    # Zones the diner may pick for this group size (empty unless the restaurant
    # offers the choice): those with an active table that fits the party.
    zones: list[str] = []
