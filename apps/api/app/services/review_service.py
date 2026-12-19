"""Review creation and retrieval service."""

from sqlalchemy import func
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.review import Review
from app.models.reservation import Reservation


# ─── Queries ──────────────────────────────────────────────────────────────────


def get_restaurant_reviews(
    db: Session,
    restaurant_id: str,
    *,
    visible_only: bool = True,
    skip: int = 0,
    limit: int = 20,
) -> tuple[list[Review], int]:
    """Return paginated reviews for a restaurant, newest first."""
    q = db.query(Review).filter(Review.restaurant_id == restaurant_id)
    if visible_only:
        q = q.filter(Review.is_visible.is_(True))
    total = q.count()
    items = q.order_by(Review.created_at.desc()).offset(skip).limit(limit).all()
    return items, total


def get_restaurant_rating(db: Session, restaurant_id: str) -> float:
    """Return the average rating for a restaurant (0.0 if no reviews)."""
    result = (
        db.query(func.avg(Review.rating))
        .filter(Review.restaurant_id == restaurant_id, Review.is_visible.is_(True))
        .scalar()
    )
    return round(float(result), 1) if result else 0.0


def get_review_by_id(db: Session, review_id: str) -> Review:
    r = db.get(Review, review_id)
    if not r:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Review not found"
        )
    return r


def has_user_reviewed_reservation(
    db: Session, reservation_id: str, user_id: str
) -> bool:
    """Check whether a user has already reviewed a specific reservation."""
    return (
        db.query(Review)
        .filter(Review.reservation_id == reservation_id, Review.user_id == user_id)
        .first()
    ) is not None


# ─── Mutations ────────────────────────────────────────────────────────────────


def create_review(
    db: Session,
    *,
    reservation_id: str,
    user_id: str,
    rating: int,
    comment: str | None = None,
) -> Review:
    """
    Create a review for a completed reservation.

    Business rules:
    - The reservation must exist and be 'completed'.
    - The reservation must belong to the reviewing user.
    - Duplicate reviews on the same reservation are not allowed.
    - Rating must be between 1 and 5.
    """
    if not (1 <= rating <= 5):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Rating must be between 1 and 5",
        )

    reservation = db.get(Reservation, reservation_id)
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Reservation not found"
        )

    if reservation.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only review your own reservations",
        )

    if reservation.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can only review completed reservations",
        )

    if has_user_reviewed_reservation(db, reservation_id, user_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already reviewed this reservation",
        )

    review = Review(
        restaurant_id=reservation.restaurant_id,
        user_id=user_id,
        reservation_id=reservation_id,
        rating=rating,
        comment=comment,
        is_visible=True,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


def hide_review(db: Session, review_id: str) -> Review:
    """Hide a review from public display (moderation action)."""
    r = get_review_by_id(db, review_id)
    r.is_visible = False
    db.commit()
    db.refresh(r)
    return r


def get_rating_distribution(db: Session, restaurant_id: str) -> dict[int, int]:
    """Return counts per star rating: {5: 12, 4: 8, 3: 3, 2: 1, 1: 0}."""
    rows = (
        db.query(Review.rating, func.count(Review.id))
        .filter(Review.restaurant_id == restaurant_id, Review.is_visible.is_(True))
        .group_by(Review.rating)
        .all()
    )
    distribution = {i: 0 for i in range(1, 6)}
    for rating, count in rows:
        distribution[rating] = count
    return distribution
