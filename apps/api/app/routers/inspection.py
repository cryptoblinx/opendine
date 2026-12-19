from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, Request, status

from app.deps import (
    CurrentUser,
    DbSession,
    require_restaurant_management_access,
)
from app.schemas.inspection import (
    InspectionTokenCreate,
    InspectionTokenCreated,
    InspectionTokenRead,
    LaborRecordsResponse,
)
from app.services import inspection_service as svc

router = APIRouter(tags=["inspection"])


def _extract_bearer_token(request: Request) -> str:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )
    return auth[len("Bearer ") :]


@router.post(
    "/restaurants/{restaurant_id}/inspection-tokens",
    response_model=InspectionTokenCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_inspection_token(
    restaurant_id: str,
    payload: InspectionTokenCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.create_inspection_token(db, restaurant_id, label=payload.label)


@router.get(
    "/restaurants/{restaurant_id}/inspection-tokens",
    response_model=list[InspectionTokenRead],
)
def list_inspection_tokens(
    restaurant_id: str,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_management_access(restaurant_id, current_user, db)
    return svc.list_inspection_tokens(db, restaurant_id)


@router.get(
    "/restaurants/{restaurant_id}/labor-records",
    response_model=LaborRecordsResponse,
)
def get_labor_records(
    restaurant_id: str,
    request: Request,
    db: DbSession,
    from_at: datetime | None = Query(None, alias="from"),
    to_at: datetime | None = Query(None, alias="to"),
):
    """Public endpoint protected by inspection token (Bearer), not JWT."""
    raw_token = _extract_bearer_token(request)
    return svc.get_labor_records(
        db, restaurant_id, raw_token, from_at=from_at, to_at=to_at
    )
