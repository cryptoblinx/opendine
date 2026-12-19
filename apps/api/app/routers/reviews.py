from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func

from app.models.review import Review
from app.schemas.review import ReviewCreate, ReviewRead, ReviewUpdate
from app.deps import CurrentUser, OptionalUser, DbSession, require_restaurant_access

router = APIRouter(tags=["reviews"])


@router.post(
    "/restaurants/{restaurant_id}/reviews",
    response_model=ReviewRead,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    restaurant_id: str, payload: ReviewCreate, current_user: CurrentUser, db: DbSession
):
    # One review per user per restaurant
    existing = (
        db.query(Review)
        .filter(
            Review.restaurant_id == restaurant_id,
            Review.user_id == current_user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409, detail="You have already reviewed this restaurant"
        )
    review = Review(
        restaurant_id=restaurant_id, user_id=current_user.id, **payload.model_dump()
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.get("/restaurants/{restaurant_id}/reviews", response_model=list[ReviewRead])
def list_reviews(
    restaurant_id: str,
    include_hidden: bool = Query(False),
    current_user: OptionalUser = None,
    db: DbSession = None,
):
    """
    Public: returns only visible reviews.
    Restaurant staff with include_hidden=true: returns all reviews.
    """
    q = db.query(Review).filter(Review.restaurant_id == restaurant_id)

    if include_hidden:
        # Requires restaurant access, so a login first
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
            )
        require_restaurant_access(restaurant_id, current_user, db)
    else:
        q = q.filter(Review.is_visible == True)  # noqa: E712

    return q.order_by(Review.created_at.desc()).all()


@router.get("/restaurants/{restaurant_id}/reviews/stats")
def review_stats(restaurant_id: str, db: DbSession = None):
    """Aggregate rating stats for a restaurant (public)."""
    rows = (
        db.query(Review.rating, func.count(Review.id).label("count"))
        .filter(Review.restaurant_id == restaurant_id, Review.is_visible == True)  # noqa: E712
        .group_by(Review.rating)
        .all()
    )
    distribution = {r: 0 for r in range(1, 6)}
    total_count = 0
    total_sum = 0
    for rating, count in rows:
        distribution[rating] = count
        total_count += count
        total_sum += rating * count

    return {
        "average": round(total_sum / total_count, 1) if total_count else 0,
        "count": total_count,
        "distribution": distribution,
    }


@router.patch("/reviews/{review_id}", response_model=ReviewRead)
def update_review(
    review_id: str, payload: ReviewUpdate, current_user: CurrentUser, db: DbSession
):
    """
    Restaurant staff can toggle is_visible.
    The original author can update their own review (rating / comment).
    """
    r = db.get(Review, review_id)
    if not r:
        raise HTTPException(status_code=404, detail="Review not found")

    if payload.is_visible is not None:
        # Only restaurant staff may change visibility
        require_restaurant_access(r.restaurant_id, current_user, db)
        r.is_visible = payload.is_visible
    else:
        # Only the author may edit content
        if r.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

    if payload.rating is not None:
        if r.user_id != current_user.id:
            raise HTTPException(
                status_code=403, detail="Only the author can edit rating/comment"
            )
        r.rating = payload.rating
    if payload.comment is not None:
        if r.user_id != current_user.id:
            raise HTTPException(
                status_code=403, detail="Only the author can edit rating/comment"
            )
        r.comment = payload.comment

    db.commit()
    db.refresh(r)
    return r
