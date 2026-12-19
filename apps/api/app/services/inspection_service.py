import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, selectinload

from app.core.security import hash_password, verify_password
from app.models.restaurant import Restaurant, RestaurantStaff
from app.models.staff_ops import LaborInspectionToken, StaffShift


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def create_inspection_token(
    db: Session,
    restaurant_id: str,
    label: str,
) -> dict[str, Any]:
    raw_token = secrets.token_urlsafe(32)
    token_hash = hash_password(raw_token)

    record = LaborInspectionToken(
        restaurant_id=restaurant_id,
        token_hash=token_hash,
        label=label,
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "label": record.label,
        "token": raw_token,
        "created_at": record.created_at,
    }


def list_inspection_tokens(
    db: Session, restaurant_id: str
) -> list[LaborInspectionToken]:
    return (
        db.query(LaborInspectionToken)
        .filter(LaborInspectionToken.restaurant_id == restaurant_id)
        .order_by(LaborInspectionToken.created_at.desc())
        .all()
    )


def _verify_inspection_token(
    db: Session, restaurant_id: str, raw_token: str
) -> LaborInspectionToken:
    tokens = list_inspection_tokens(db, restaurant_id)
    now = _utc_now()
    for t in tokens:
        if t.expires_at is not None:
            exp = (
                t.expires_at
                if t.expires_at.tzinfo
                else t.expires_at.replace(tzinfo=timezone.utc)
            )
            if now > exp:
                continue
        if verify_password(raw_token, t.token_hash):
            t.last_used_at = now
            db.commit()
            return t
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired inspection token",
    )


def get_labor_records(
    db: Session,
    restaurant_id: str,
    raw_token: str,
    from_at: datetime | None = None,
    to_at: datetime | None = None,
) -> dict[str, Any]:
    _verify_inspection_token(db, restaurant_id, raw_token)

    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).first()
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    q = (
        db.query(StaffShift)
        .options(
            selectinload(StaffShift.staff_member).selectinload(RestaurantStaff.user)
        )
        .filter(
            StaffShift.restaurant_id == restaurant_id,
            StaffShift.status.in_(["completed", "in_progress"]),
        )
    )
    if from_at:
        q = q.filter(StaffShift.scheduled_start_at >= from_at)
    if to_at:
        q = q.filter(StaffShift.scheduled_start_at <= to_at)

    shifts = q.order_by(StaffShift.scheduled_start_at.desc()).all()

    shift_records = []
    for s in shifts:
        user = s.staff_member.user if s.staff_member else None
        shift_records.append(
            {
                "shift_id": s.id,
                "worker_name": user.full_name if user else "Unknown",
                "worker_email": user.email if user else "Unknown",
                "clock_in": s.actual_clock_in_at.isoformat()
                if s.actual_clock_in_at
                else None,
                "clock_out": s.actual_clock_out_at.isoformat()
                if s.actual_clock_out_at
                else None,
                "break_minutes": s.break_minutes or 0,
                "overtime_minutes": s.overtime_minutes,
                "overtime_type": s.overtime_type,
                "status": s.status,
            }
        )

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant.name,
        "generated_at": _utc_now().isoformat(),
        "from_date": from_at.isoformat() if from_at else None,
        "to_date": to_at.isoformat() if to_at else None,
        "shifts": shift_records,
    }
