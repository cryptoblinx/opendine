"""User management service."""

from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.core.security import hash_password
from app.models.user import User
from app.models.reservation import Reservation


# ─── Queries ──────────────────────────────────────────────────────────────────


def get_user_by_id(db: Session, user_id: str) -> User:
    """Return a user by ID or raise 404."""
    u = db.get(User, user_id)
    if not u or not u.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return u


def get_user_by_email(db: Session, email: str) -> User | None:
    """Return a user by email (case-insensitive), or None if not found."""
    return db.query(User).filter(User.email == email.lower().strip()).first()


def get_all_users(
    db: Session,
    *,
    role: str | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 50,
) -> tuple[list[User], int]:
    """Return a paginated list of users (platform admin use)."""
    q = db.query(User).filter(User.is_active.is_(True))
    if role:
        q = q.filter(User.role == role)
    if search:
        pattern = f"%{search.lower()}%"
        from sqlalchemy import func

        q = q.filter(
            func.lower(User.full_name).like(pattern)
            | func.lower(User.email).like(pattern)
        )
    total = q.count()
    items = q.order_by(User.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


# ─── Mutations ────────────────────────────────────────────────────────────────


def create_user(db: Session, data: dict[str, Any]) -> User:
    """
    Create a new user.
    The `password` key (plaintext) will be hashed and stored as `hashed_password`.
    """
    if get_user_by_email(db, data["email"]):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    plaintext_password = data.pop("password", None)
    if not plaintext_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password is required",
        )

    user = User(
        **data,
        email=data["email"].lower().strip(),
        hashed_password=hash_password(plaintext_password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user(db: Session, user_id: str, data: dict[str, Any]) -> User:
    """Partial update of a user's profile. Email and password handled separately."""
    u = get_user_by_id(db, user_id)

    # Handle password change
    new_password = data.pop("password", None)
    if new_password:
        u.hashed_password = hash_password(new_password)

    # Handle email change — check uniqueness
    new_email = data.pop("email", None)
    if new_email and new_email.lower() != u.email:
        if get_user_by_email(db, new_email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already in use",
            )
        u.email = new_email.lower().strip()

    for key, value in data.items():
        if hasattr(u, key) and value is not None:
            setattr(u, key, value)

    u.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(u)
    return u


def deactivate_user(db: Session, user_id: str) -> User:
    """Soft-delete a user account."""
    u = get_user_by_id(db, user_id)
    u.is_active = False
    u.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(u)
    return u


def update_push_token(db: Session, user_id: str, token: str | None) -> User:
    """Update the Expo push notification token for a user."""
    u = get_user_by_id(db, user_id)
    u.expo_push_token = token
    u.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(u)
    return u


# ─── Reservation History ──────────────────────────────────────────────────────


def get_user_reservations(
    db: Session,
    user_id: str,
    *,
    status: str | None = None,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Reservation], int]:
    """Return a user's reservation history, most recent first."""
    q = db.query(Reservation).filter(Reservation.user_id == user_id)
    if status:
        q = q.filter(Reservation.status == status)
    total = q.count()
    items = (
        q.order_by(
            Reservation.reservation_date.desc(), Reservation.reservation_start.desc()
        )
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total
