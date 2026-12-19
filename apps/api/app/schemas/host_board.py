from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


HostService = Literal["all", "lunch", "dinner"]
AssignmentSource = Literal["auto", "manual"]
AutoAssignService = Literal["lunch", "dinner"]
SlotState = Literal["available", "limited", "full", "closed"]
TableBoardState = Literal[
    "free", "reserved", "session_open", "session_blocked", "inactive"
]


class HostBoardServiceWindow(BaseModel):
    key: Literal["lunch", "dinner"]
    label: str
    start: str  # HH:MM
    end: str  # HH:MM


class HostBoardSlot(BaseModel):
    time: str  # HH:MM
    state: SlotState
    available_tables: int
    total_tables: int
    blocked_tables: int
    blocked_by_reservations: int = 0
    blocked_by_sessions: int = 0
    reservation_count: int
    reason: Optional[str] = None


class HostBoardTableSummary(BaseModel):
    id: str
    name: str
    min_capacity: int
    max_capacity: int
    zone: Optional[str] = None
    is_active: bool
    current_state: TableBoardState
    next_reservation_time: Optional[str] = None
    assigned_server_id: Optional[str] = None
    assigned_server: Optional[str] = None
    assignment_service: Optional[HostService] = None
    assignment_source: Optional[AssignmentSource] = None


class HostBoardReservationSummary(BaseModel):
    id: str
    table_id: Optional[str] = None
    reservation_start: str
    reservation_end: str
    party_size: int
    status: str
    source: str
    guest_name: Optional[str] = None
    guest_phone: Optional[str] = None
    notes: Optional[str] = None
    requested_zone: Optional[str] = None


class HostBoardSessionSummary(BaseModel):
    id: str
    table_id: str
    reservation_id: Optional[str] = None
    session_start: str
    session_end: Optional[str] = None
    status: str


class HostBoardDataResponse(BaseModel):
    restaurant_id: str
    date: date
    service: HostService
    slot_interval_minutes: int
    party_size_filter: Optional[int] = None
    zone_filter: Optional[str] = None
    services: list[HostBoardServiceWindow]
    sections: list[str]
    slots: list[HostBoardSlot]
    tables: list[HostBoardTableSummary]
    reservations: list[HostBoardReservationSummary]
    sessions: list[HostBoardSessionSummary]
    waitlist_count: int
    # The app can split the tables among the waiters on shift.
    auto_assign_available: bool = False


class HostBoardRecommendedTable(BaseModel):
    id: str
    name: str
    min_capacity: int
    max_capacity: int
    zone: Optional[str] = None


class HostBoardBlockedTableReason(BaseModel):
    table_id: str
    table_name: str
    reason: str
    reservation_id: Optional[str] = None
    session_id: Optional[str] = None


class HostBoardInspectionResponse(BaseModel):
    restaurant_id: str
    date: date
    time: str
    party_size: int
    zone_filter: Optional[str] = None
    is_available: bool
    slot_state: SlotState
    reason: Optional[str] = None
    recommended_tables: list[HostBoardRecommendedTable]
    alternative_times: list[str]
    blocked_tables: list[HostBoardBlockedTableReason]


class HostBoardMoveReservationRequest(BaseModel):
    reservation_date: date
    reservation_start: str = Field(description="HH:MM")
    party_size: Optional[int] = Field(default=None, ge=1, le=20)
    table_id: Optional[str] = None

    @field_validator("reservation_start")
    @classmethod
    def validate_time_format(cls, v: str) -> str:
        parts = v.split(":")
        if len(parts) != 2:
            raise ValueError("reservation_start must be in HH:MM format")
        hour, minute = parts
        if not (hour.isdigit() and minute.isdigit()):
            raise ValueError("reservation_start must be in HH:MM format")
        h, m = int(hour), int(minute)
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError("Invalid reservation_start time value")
        return f"{h:02d}:{m:02d}"


class HostBoardAssignmentRead(BaseModel):
    id: str
    restaurant_id: str
    table_id: str
    table_name: str
    staff_id: str
    staff_name: str
    assignment_date: date
    service: HostService
    source: AssignmentSource = "manual"
    created_at: datetime
    updated_at: datetime


class HostBoardUpsertAssignmentRequest(BaseModel):
    assignment_date: date
    service: HostService = "all"
    staff_id: str


class AutoAssignRequest(BaseModel):
    date: date
    service: AutoAssignService
    mode: Literal["if_empty", "redo"] = "if_empty"


class AutoAssignResponse(BaseModel):
    method: Literal["ai", "rule", "none"]
    reason: Optional[
        Literal[
            "already_assigned", "no_servers_on_shift", "service_closed", "past_date"
        ]
    ] = None
    assignments: list[HostBoardAssignmentRead]
