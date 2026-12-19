from datetime import date

from fastapi import APIRouter, HTTPException, Query, status

from app.deps import CurrentUser, DbSession, require_restaurant_access
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.schemas.host_board import (
    AutoAssignRequest,
    AutoAssignResponse,
    HostBoardAssignmentRead,
    HostBoardDataResponse,
    HostBoardInspectionResponse,
    HostBoardMoveReservationRequest,
    HostBoardUpsertAssignmentRequest,
    HostService,
)
from app.schemas.reservation import ReservationRead
from app.services import host_board_service as svc
from app.services import waiter_auto_assign_service as auto_svc

router = APIRouter(
    prefix="/restaurants/{restaurant_id}/host-board", tags=["host_board"]
)


def _get_restaurant_or_404(db: DbSession, restaurant_id: str) -> Restaurant:
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


@router.get("", response_model=HostBoardDataResponse)
def get_host_board(
    restaurant_id: str,
    board_date: date = Query(..., alias="date"),
    service: HostService = Query("all"),
    party_size: int | None = Query(None, ge=1, le=20),
    zone: str | None = Query(None),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    restaurant = _get_restaurant_or_404(db, restaurant_id)
    data = svc.get_host_board_data(
        db,
        restaurant,
        board_date,
        service=service,
        party_size_filter=party_size,
        zone_filter=zone,
    )
    return data.model_copy(
        update={"auto_assign_available": auto_svc.auto_assign_available(restaurant)}
    )


@router.get("/inspect", response_model=HostBoardInspectionResponse)
def inspect_host_board_slot(
    restaurant_id: str,
    board_date: date = Query(..., alias="date"),
    slot_time: str = Query(..., alias="time"),
    party_size: int = Query(..., ge=1, le=20),
    zone: str | None = Query(None),
    exclude_reservation_id: str | None = Query(None),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    restaurant = _get_restaurant_or_404(db, restaurant_id)
    parsed_time = svc.parse_hhmm(slot_time)
    return svc.inspect_slot(
        db,
        restaurant,
        board_date,
        parsed_time,
        party_size=party_size,
        zone_filter=zone,
        exclude_reservation_id=exclude_reservation_id,
    )


@router.post(
    "/reservations/{reservation_id}/move",
    response_model=ReservationRead,
    status_code=status.HTTP_200_OK,
)
def move_reservation(
    restaurant_id: str,
    reservation_id: str,
    payload: HostBoardMoveReservationRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_access(restaurant_id, current_user, db)
    restaurant = _get_restaurant_or_404(db, restaurant_id)

    reservation = db.get(Reservation, reservation_id)
    if not reservation or reservation.restaurant_id != restaurant_id:
        raise HTTPException(status_code=404, detail="Reservation not found")

    moved = svc.move_reservation(db, restaurant, reservation, payload)
    return moved


@router.get("/assignments", response_model=list[HostBoardAssignmentRead])
def list_table_server_assignments(
    restaurant_id: str,
    assignment_date: date = Query(..., alias="date"),
    service: HostService = Query("all"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    _get_restaurant_or_404(db, restaurant_id)
    return svc.list_assignments(
        db,
        restaurant_id=restaurant_id,
        assignment_date=assignment_date,
        service=service,
    )


@router.put(
    "/tables/{table_id}/assignment",
    response_model=HostBoardAssignmentRead,
    status_code=status.HTTP_200_OK,
)
def upsert_table_server_assignment(
    restaurant_id: str,
    table_id: str,
    payload: HostBoardUpsertAssignmentRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    require_restaurant_access(restaurant_id, current_user, db)
    restaurant = _get_restaurant_or_404(db, restaurant_id)
    return svc.upsert_assignment(
        db,
        restaurant=restaurant,
        table_id=table_id,
        payload=payload,
    )


@router.delete("/tables/{table_id}/assignment", status_code=status.HTTP_204_NO_CONTENT)
def delete_table_server_assignment(
    restaurant_id: str,
    table_id: str,
    assignment_date: date = Query(..., alias="date"),
    service: HostService = Query("all"),
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    _get_restaurant_or_404(db, restaurant_id)
    svc.delete_assignment(
        db,
        restaurant_id=restaurant_id,
        table_id=table_id,
        assignment_date=assignment_date,
        service=service,
    )


@router.post("/auto-assign", response_model=AutoAssignResponse)
def auto_assign_tables(
    restaurant_id: str,
    payload: AutoAssignRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    """Split the service's tables among the waiters on the shift rota."""
    require_restaurant_access(restaurant_id, current_user, db)
    restaurant = _get_restaurant_or_404(db, restaurant_id)
    if not auto_svc.auto_assign_available(restaurant):
        raise HTTPException(status_code=403, detail="auto_assign_unavailable")
    return auto_svc.auto_assign(
        db, restaurant, payload.date, payload.service, payload.mode
    )
