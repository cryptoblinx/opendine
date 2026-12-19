from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.restaurant import RestaurantStaff
from app.models.staff_ops import StaffShift, StaffShiftCorrection
from app.models.user import User
from app.services.staff_ops_service import get_shift


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _get_correction(
    db: Session, restaurant_id: str, correction_id: str
) -> StaffShiftCorrection:
    correction = (
        db.query(StaffShiftCorrection)
        .filter(
            StaffShiftCorrection.id == correction_id,
            StaffShiftCorrection.restaurant_id == restaurant_id,
        )
        .first()
    )
    if not correction:
        raise HTTPException(status_code=404, detail="Correction not found")
    return correction


def propose_correction(
    db: Session,
    restaurant_id: str,
    shift_id: str,
    field_name: str,
    new_value: str,
    proposed_by_user_id: str,
    reason: str | None = None,
) -> StaffShiftCorrection:
    shift = get_shift(db, restaurant_id, shift_id)

    old_value: str | None = None
    if field_name == "clock_in":
        old_value = (
            shift.actual_clock_in_at.isoformat() if shift.actual_clock_in_at else None
        )
    elif field_name == "clock_out":
        old_value = (
            shift.actual_clock_out_at.isoformat() if shift.actual_clock_out_at else None
        )
    elif field_name == "notes":
        old_value = shift.notes

    correction = StaffShiftCorrection(
        restaurant_id=restaurant_id,
        shift_id=shift.id,
        staff_id=shift.staff_id,
        proposed_by_user_id=proposed_by_user_id,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        reason=reason,
        status="pending",
    )
    db.add(correction)
    db.commit()
    db.refresh(correction)
    return correction


def _apply_correction(db: Session, correction: StaffShiftCorrection) -> None:
    shift = db.query(StaffShift).filter(StaffShift.id == correction.shift_id).first()
    if not shift:
        return

    def _parse_dt(value: str) -> datetime:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    if correction.field_name == "clock_in":
        shift.actual_clock_in_at = _parse_dt(correction.new_value)
    elif correction.field_name == "clock_out":
        shift.actual_clock_out_at = _parse_dt(correction.new_value)
    elif correction.field_name == "notes":
        shift.notes = correction.new_value
    shift.updated_at = _utc_now()


def _is_restaurant_manager(restaurant_id: str, current_user: User, db: Session) -> bool:
    """Return True if current_user has management-level access to restaurant_id."""
    from app.deps import require_restaurant_management_access

    try:
        require_restaurant_management_access(restaurant_id, current_user, db)
        return True
    except HTTPException:
        return False


def approve_correction(
    db: Session,
    restaurant_id: str,
    correction_id: str,
    current_user: User,
) -> StaffShiftCorrection:
    correction = _get_correction(db, restaurant_id, correction_id)
    staff = (
        db.query(RestaurantStaff)
        .filter(
            RestaurantStaff.id == correction.staff_id,
            RestaurantStaff.restaurant_id == restaurant_id,
        )
        .first()
    )
    is_employee = staff is not None and staff.user_id == current_user.id
    is_manager = _is_restaurant_manager(restaurant_id, current_user, db)
    if not is_employee and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to approve this correction",
        )
    if correction.status != "pending":
        raise HTTPException(status_code=409, detail="Correction is not pending")

    _apply_correction(db, correction)
    correction.status = "approved"
    correction.reviewed_at = _utc_now()
    db.commit()
    db.refresh(correction)
    return correction


def reject_correction(
    db: Session,
    restaurant_id: str,
    correction_id: str,
    current_user: User,
) -> StaffShiftCorrection:
    correction = _get_correction(db, restaurant_id, correction_id)
    staff = (
        db.query(RestaurantStaff)
        .filter(
            RestaurantStaff.id == correction.staff_id,
            RestaurantStaff.restaurant_id == restaurant_id,
        )
        .first()
    )
    is_employee = staff is not None and staff.user_id == current_user.id
    is_manager = _is_restaurant_manager(restaurant_id, current_user, db)
    if not is_employee and not is_manager:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to reject this correction",
        )
    if correction.status != "pending":
        raise HTTPException(status_code=409, detail="Correction is not pending")

    correction.status = "rejected"
    correction.reviewed_at = _utc_now()
    db.commit()
    db.refresh(correction)
    return correction


def list_corrections(
    db: Session,
    restaurant_id: str,
    *,
    shift_id: str | None = None,
    staff_id: str | None = None,
    status_filter: str | None = None,
) -> list[StaffShiftCorrection]:
    from sqlalchemy.orm import joinedload

    q = (
        db.query(StaffShiftCorrection)
        .options(
            joinedload(StaffShiftCorrection.staff_member).joinedload(
                RestaurantStaff.user
            ),
            joinedload(StaffShiftCorrection.proposed_by),
        )
        .filter(StaffShiftCorrection.restaurant_id == restaurant_id)
    )
    if shift_id:
        q = q.filter(StaffShiftCorrection.shift_id == shift_id)
    if staff_id:
        q = q.filter(StaffShiftCorrection.staff_id == staff_id)
    if status_filter:
        q = q.filter(StaffShiftCorrection.status == status_filter)
    return q.order_by(StaffShiftCorrection.created_at.desc()).all()


def list_restaurant_corrections(
    db: Session,
    restaurant_id: str,
    status_filter: str | None = None,
) -> list[StaffShiftCorrection]:
    """List all corrections for a restaurant across all shifts."""
    return list_corrections(db, restaurant_id, status_filter=status_filter)
