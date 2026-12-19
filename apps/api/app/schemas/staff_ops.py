from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, computed_field


StaffRole = Literal["manager", "host", "server", "runner", "staff"]
ShiftStatus = Literal["scheduled", "in_progress", "completed", "cancelled", "no_show"]
ClockEventType = Literal["clock_in", "clock_out", "break_start", "break_end"]


class StaffUserRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    is_active: bool


class StaffMemberCreate(BaseModel):
    # A name made only of spaces must fail min_length, so strip before validating.
    model_config = {"str_strip_whitespace": True}

    email: EmailStr
    full_name: str = Field(min_length=2)
    phone: Optional[str] = None
    role: StaffRole = "staff"


class StaffMemberUpdate(BaseModel):
    model_config = {"str_strip_whitespace": True}

    full_name: Optional[str] = Field(default=None, min_length=2)
    phone: Optional[str] = None
    role: Optional[StaffRole] = None
    is_active: Optional[bool] = None


class StaffMemberRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    user_id: str
    role: StaffRole
    is_active: bool
    created_at: datetime
    updated_at: datetime
    user: StaffUserRead
    pin_hash: Optional[str] = Field(default=None, exclude=True, repr=False)

    @computed_field  # type: ignore[misc]
    @property
    def has_pin(self) -> bool:
        return self.pin_hash is not None


class StaffMembershipRead(BaseModel):
    """One restaurant the caller works at, as the web needs it to route them."""

    staff_id: str
    restaurant_id: str
    restaurant_name: str
    role: StaffRole


class StaffShiftCreate(BaseModel):
    staff_id: str
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    notes: Optional[str] = None


class StaffShiftUpdate(BaseModel):
    scheduled_start_at: Optional[datetime] = None
    scheduled_end_at: Optional[datetime] = None
    notes: Optional[str] = None
    status: Optional[ShiftStatus] = None


OvertimeType = Literal["pay", "time_off"]


class OvertimeUpdate(BaseModel):
    overtime_minutes: int = Field(ge=0)
    overtime_type: OvertimeType


class StaffShiftRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    staff_id: str
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    actual_clock_in_at: Optional[datetime] = None
    actual_clock_out_at: Optional[datetime] = None
    status: ShiftStatus
    notes: Optional[str] = None
    break_minutes: int = 0
    overtime_minutes: Optional[int] = None
    overtime_type: Optional[str] = None
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime
    staff_member: StaffMemberRead


class StaffClockAction(BaseModel):
    note: Optional[str] = None
    source: str = "dashboard"


class StaffPinSet(BaseModel):
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")


class PinClockAction(BaseModel):
    pin: str = Field(min_length=4, max_length=4, pattern=r"^\d{4}$")
    note: Optional[str] = None
    source: str = "terminal"


class StaffClockEventRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    staff_id: str
    shift_id: Optional[str] = None
    event_type: ClockEventType
    occurred_at: datetime
    actor_user_id: str
    source: str
    note: Optional[str] = None
    created_at: datetime


class TimesheetRead(BaseModel):
    shifts: list[StaffShiftRead]
    total_worked_minutes: int
    total_break_minutes: int
    total_overtime_minutes: int
