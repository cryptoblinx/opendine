from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class InspectionTokenCreate(BaseModel):
    label: str


class InspectionTokenCreated(BaseModel):
    id: str
    label: str
    token: str  # returned only once at creation
    created_at: datetime


class InspectionTokenRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    label: str
    created_at: datetime
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]


class ShiftRecord(BaseModel):
    shift_id: str
    worker_name: str
    worker_email: str
    clock_in: Optional[str]
    clock_out: Optional[str]
    break_minutes: int
    overtime_minutes: Optional[int]
    overtime_type: Optional[str]
    status: str


class LaborRecordsResponse(BaseModel):
    restaurant_id: str
    restaurant_name: str
    generated_at: str
    from_date: Optional[str]
    to_date: Optional[str]
    shifts: list[ShiftRecord]
