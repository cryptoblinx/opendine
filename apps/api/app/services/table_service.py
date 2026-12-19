"""Table CRUD service."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.table import Table


# ─── Queries ──────────────────────────────────────────────────────────────────


def get_tables(
    db: Session,
    restaurant_id: str,
    *,
    active_only: bool = True,
    zone: str | None = None,
) -> list[Table]:
    """Return all tables for a restaurant, optionally filtered by zone."""
    q = db.query(Table).filter(Table.restaurant_id == restaurant_id)
    if active_only:
        q = q.filter(Table.is_active.is_(True))
    if zone:
        q = q.filter(Table.zone == zone)
    return q.order_by(Table.name).all()


def get_table_by_id(db: Session, table_id: str) -> Table:
    """Return a table or raise 404."""
    t = db.get(Table, table_id)
    if not t:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Table not found"
        )
    return t


def get_available_zones(db: Session, restaurant_id: str) -> list[str]:
    """Return distinct zones that have at least one active table."""
    rows = (
        db.query(Table.zone)
        .filter(
            Table.restaurant_id == restaurant_id,
            Table.is_active.is_(True),
            Table.zone.isnot(None),
        )
        .distinct()
        .all()
    )
    return [r[0] for r in rows if r[0]]


# ─── Mutations ────────────────────────────────────────────────────────────────


def create_table(db: Session, restaurant_id: str, data: dict[str, Any]) -> Table:
    """Create a new table for a restaurant."""
    table = Table(restaurant_id=restaurant_id, **data)
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


def update_table(db: Session, table_id: str, data: dict[str, Any]) -> Table:
    """Partial update a table's properties."""
    t = get_table_by_id(db, table_id)
    for key, value in data.items():
        if hasattr(t, key) and value is not None:
            setattr(t, key, value)
    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    return t


def archive_table(db: Session, table_id: str) -> Table:
    """
    Soft-delete a table by marking it inactive.
    Existing reservations for this table are NOT affected.
    """
    t = get_table_by_id(db, table_id)
    t.is_active = False
    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    return t


def restore_table(db: Session, table_id: str) -> Table:
    """Re-activate a previously archived table."""
    t = db.get(Table, table_id)
    if not t:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Table not found"
        )
    t.is_active = True
    t.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(t)
    return t
