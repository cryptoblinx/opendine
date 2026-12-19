from datetime import datetime, date, time
from typing import Optional, Literal
from pydantic import BaseModel, field_validator
import re
from app.schemas.restaurant import TableZone


class ReservationCreate(BaseModel):
    restaurant_id: str
    party_size: int
    reservation_date: date
    reservation_start: str  # "HH:MM"
    # Keep in step with Reservation.source's enum and migration 035. Three
    # copies of this list exist — model, migration, schema — and the schema is
    # the one that rejects at the door: a value the model accepts still 422s
    # here.
    source: Optional[
        Literal["app", "web", "phone", "walk_in", "staff", "whatsapp", "agent", "voice"]
    ] = None
    notes: Optional[str] = None
    special_requests: Optional[str] = None
    # Terrace, inside...: honoured only when the restaurant offers the choice.
    zone: Optional[TableZone] = None

    @field_validator("reservation_start")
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

    @field_validator("reservation_date")
    @classmethod
    def validate_not_past(cls, v: date) -> date:
        from app.core.timezone import default_today

        if v < default_today():
            raise ValueError("Cannot make reservations in the past")
        return v


class ReservationUpdate(BaseModel):
    status: Optional[
        Literal["pending", "confirmed", "cancelled", "completed", "no_show"]
    ] = None
    # No table_id: the diner never picks a table, and staff move a booking on
    # the host board, which checks the table is free and fits the party.
    notes: Optional[str] = None
    special_requests: Optional[str] = None


class UserMinRead(BaseModel):
    model_config = {"from_attributes": True}
    id: str
    full_name: str
    email: str
    phone: Optional[str] = None


class TableMinRead(BaseModel):
    model_config = {"from_attributes": True}
    id: str
    name: str
    zone: Optional[str] = None


class RestaurantMinRead(BaseModel):
    model_config = {"from_attributes": True}
    id: str
    slug: str
    name: str
    city: str
    cover_image_url: Optional[str] = None


class ReservationRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    user_id: str
    table_id: Optional[str] = None
    party_size: int
    reservation_date: date
    reservation_start: time  # correctly typed as time
    reservation_end: time  # correctly typed as time
    status: str
    notes: Optional[str] = None
    special_requests: Optional[str] = None
    requested_zone: Optional[str] = None
    source: str
    user: Optional[UserMinRead] = None
    table: Optional[TableMinRead] = None
    restaurant: Optional[RestaurantMinRead] = None
    created_at: datetime
    updated_at: datetime
