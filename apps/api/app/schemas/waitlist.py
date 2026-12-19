from datetime import datetime, date
from typing import Optional, Literal
from pydantic import BaseModel


class UserMinRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    full_name: str
    email: str
    phone: Optional[str] = None


class WaitlistCreate(BaseModel):
    restaurant_id: str
    requested_date: date
    requested_time: str  # "HH:MM"
    party_size: int
    notes: Optional[str] = None


class WaitlistUpdate(BaseModel):
    status: Optional[
        Literal["waiting", "notified", "confirmed", "cancelled", "expired"]
    ] = None


class WaitlistRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    user_id: str
    requested_date: date
    requested_time: str
    party_size: int
    status: str
    notes: Optional[str] = None
    user: Optional[UserMinRead] = None
    created_at: datetime
    updated_at: datetime
