from fastapi import APIRouter, HTTPException, Query, status

from app.deps import (
    CurrentUser,
    DbSession,
    get_restaurant_staff_membership,
    require_restaurant_management_access,
)
from app.schemas.corrections import (
    CorrectionPropose,
    CorrectionRead,
    CorrectionReadEnriched,
)
from app.services import corrections_service as svc

router = APIRouter(tags=["corrections"])


@router.post(
    "/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
    response_model=CorrectionRead,
    status_code=status.HTTP_201_CREATED,
)
def propose_correction(
    restaurant_id: str,
    shift_id: str,
    payload: CorrectionPropose,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.propose_correction(
        db,
        restaurant_id,
        shift_id,
        field_name=payload.field_name,
        new_value=payload.new_value,
        proposed_by_user_id=current_user.id,
        reason=payload.reason,
    )


@router.get(
    "/restaurants/{restaurant_id}/corrections",
    response_model=list[CorrectionReadEnriched],
)
def list_restaurant_corrections(
    restaurant_id: str,
    status_filter: str | None = Query(None, alias="status"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    """List all corrections for a restaurant across all shifts. Requires management access."""
    require_restaurant_management_access(restaurant_id, current_user, db)
    corrections = svc.list_restaurant_corrections(
        db, restaurant_id, status_filter=status_filter
    )
    return [
        CorrectionReadEnriched(
            **CorrectionRead.model_validate(c).model_dump(),
            employee_name=(
                c.staff_member.user.full_name
                if c.staff_member and c.staff_member.user
                else ""
            ),
            proposed_by_name=c.proposed_by.full_name if c.proposed_by else "",
            field=c.field_name,
        )
        for c in corrections
    ]


@router.get(
    "/restaurants/{restaurant_id}/shifts/{shift_id}/corrections",
    response_model=list[CorrectionRead],
)
def list_shift_corrections(
    restaurant_id: str,
    shift_id: str,
    status_filter: str | None = Query(None, alias="status"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.list_corrections(
        db, restaurant_id, shift_id=shift_id, status_filter=status_filter
    )


@router.post(
    "/restaurants/{restaurant_id}/corrections/{correction_id}/approve",
    response_model=CorrectionRead,
)
def approve_correction(
    restaurant_id: str,
    correction_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    return svc.approve_correction(db, restaurant_id, correction_id, current_user)


@router.post(
    "/restaurants/{restaurant_id}/corrections/{correction_id}/reject",
    response_model=CorrectionRead,
)
def reject_correction(
    restaurant_id: str,
    correction_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    return svc.reject_correction(db, restaurant_id, correction_id, current_user)


@router.get(
    "/restaurants/{restaurant_id}/staff/me/corrections",
    response_model=list[CorrectionRead],
)
def my_pending_corrections(
    restaurant_id: str,
    status_filter: str | None = Query("pending", alias="status"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    membership = get_restaurant_staff_membership(restaurant_id, current_user.id, db)
    if not membership:
        raise HTTPException(
            status_code=403, detail="Not a staff member of this restaurant"
        )
    return svc.list_corrections(
        db, restaurant_id, staff_id=membership.id, status_filter=status_filter
    )
