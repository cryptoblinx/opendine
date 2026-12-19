from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class GuestProfileRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    user_id: str
    total_reservations: int
    completed_visits: int
    no_show_count: int
    cancelled_count: int
    total_covers: int
    first_visit_date: Optional[date] = None
    last_visit_date: Optional[date] = None
    is_vip: bool
    tags: Optional[list[str]] = None
    internal_notes: Optional[str] = None
    avg_party_size: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_orm_with_tags(cls, obj: object) -> "GuestProfileRead":
        completed = getattr(obj, "completed_visits", 0)
        covers = getattr(obj, "total_covers", 0)
        return cls(
            id=obj.id,
            restaurant_id=obj.restaurant_id,
            user_id=obj.user_id,
            total_reservations=obj.total_reservations,
            completed_visits=completed,
            no_show_count=obj.no_show_count,
            cancelled_count=obj.cancelled_count,
            total_covers=covers,
            first_visit_date=obj.first_visit_date,
            last_visit_date=obj.last_visit_date,
            is_vip=obj.is_vip,
            tags=obj.get_tags(),
            internal_notes=obj.internal_notes,
            avg_party_size=round(covers / completed, 1) if completed > 0 else None,
            created_at=obj.created_at,
            updated_at=obj.updated_at,
        )


class GuestProfileUpdate(BaseModel):
    """Fields that restaurant staff can edit."""

    is_vip: Optional[bool] = None
    tags: Optional[list[str]] = None
    internal_notes: Optional[str] = None


class GuestProfileWithUser(GuestProfileRead):
    """Enriched profile including user identity for the Customers page."""

    full_name: str
    email: str
    phone: Optional[str] = None
