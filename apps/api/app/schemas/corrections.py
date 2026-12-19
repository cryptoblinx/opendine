from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel

CorrectionStatus = Literal["pending", "approved", "rejected"]
CorrectableField = Literal["clock_in", "clock_out", "notes"]


class CorrectionPropose(BaseModel):
    field_name: CorrectableField
    new_value: str
    reason: Optional[str] = None


class CorrectionRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    shift_id: str
    staff_id: str
    proposed_by_user_id: str
    field_name: str
    old_value: Optional[str]
    new_value: str
    reason: Optional[str]
    status: CorrectionStatus
    reviewed_at: Optional[datetime]
    created_at: datetime


class CorrectionReadEnriched(CorrectionRead):
    """Extended read schema for manager inbox — includes display names and field alias."""

    employee_name: str = ""
    proposed_by_name: str = ""
    field: str = ""
