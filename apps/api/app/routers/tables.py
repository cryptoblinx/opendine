from fastapi import APIRouter, HTTPException, status

from app.schemas.table import TableCreate, TableRead, TableUpdate
from app.deps import (
    CurrentUser,
    DbSession,
    require_operable_restaurant,
    require_restaurant_access,
)
from app.services import table_service as svc

router = APIRouter(tags=["tables"])


@router.get("/restaurants/{restaurant_id}/tables", response_model=list[TableRead])
def list_tables(
    restaurant_id: str,
    zone: str | None = None,
    active_only: bool = True,
    current_user: CurrentUser = None,
    db: DbSession = None,
):
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.get_tables(db, restaurant_id, active_only=active_only, zone=zone)


@router.post(
    "/restaurants/{restaurant_id}/tables",
    response_model=TableRead,
    status_code=status.HTTP_201_CREATED,
)
def create_table(
    restaurant_id: str, payload: TableCreate, current_user: CurrentUser, db: DbSession
):
    require_operable_restaurant(restaurant_id, current_user, db)
    if payload.min_capacity > payload.max_capacity:
        raise HTTPException(
            status_code=400, detail="min_capacity cannot exceed max_capacity"
        )
    return svc.create_table(db, restaurant_id, payload.model_dump())


@router.patch("/tables/{table_id}", response_model=TableRead)
def update_table(
    table_id: str, payload: TableUpdate, current_user: CurrentUser, db: DbSession
):
    table = svc.get_table_by_id(db, table_id)
    require_operable_restaurant(table.restaurant_id, current_user, db)

    next_min = (
        payload.min_capacity if payload.min_capacity is not None else table.min_capacity
    )
    next_max = (
        payload.max_capacity if payload.max_capacity is not None else table.max_capacity
    )
    if next_min > next_max:
        raise HTTPException(
            status_code=400, detail="min_capacity cannot exceed max_capacity"
        )

    return svc.update_table(db, table_id, payload.model_dump(exclude_unset=True))


@router.delete("/tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_table(table_id: str, current_user: CurrentUser, db: DbSession):
    table = svc.get_table_by_id(db, table_id)
    require_operable_restaurant(table.restaurant_id, current_user, db)
    svc.archive_table(db, table_id)


@router.post("/tables/{table_id}/restore", response_model=TableRead)
def restore_table(table_id: str, current_user: CurrentUser, db: DbSession):
    """Re-activate an archived table."""
    table = svc.get_table_by_id(db, table_id)
    require_operable_restaurant(table.restaurant_id, current_user, db)
    return svc.restore_table(db, table_id)


@router.get("/restaurants/{restaurant_id}/zones", response_model=list[str])
def list_zones(restaurant_id: str, current_user: CurrentUser, db: DbSession):
    """Return distinct table zones for layout display."""
    require_restaurant_access(restaurant_id, current_user, db)
    return svc.get_available_zones(db, restaurant_id)
