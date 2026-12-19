import hashlib
from datetime import datetime, timezone
from typing import Annotated, Optional
from fastapi import Cookie, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models.agent_api_key import AgentApiKey
from app.models.user import User

# auto_error=False so cookie-authenticated requests don't get a 403 from the bearer scheme
_optional_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials], Depends(_optional_bearer)
    ],
    db: Annotated[Session, Depends(get_db)],
    access_token: Annotated[Optional[str], Cookie()] = None,
) -> User:
    token = credentials.credentials if credentials else access_token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    decoded = decode_token(token)
    if not decoded:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )
    user_id, token_version = decoded
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )
    if user.token_version != token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        )
    return user


def require_role(*roles: str):
    def checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(roles)}",
            )
        return current_user

    return checker


def _runs_the_restaurant(restaurant, current_user: User, db: Session) -> bool:
    """Its owner, or an ACTIVE member of its staff with role="manager".

    Removing someone from the staff is a soft delete — the row stays, marked
    inactive, so their shifts survive for the labour inspection — and their
    login stays valid. So a row alone is not enough: an inactive one used to
    let a removed employee edit the restaurant and read its bookings.
    """
    if restaurant.owner_id == current_user.id:
        return True
    membership = get_restaurant_staff_membership(
        restaurant.id, current_user.id, db, active_only=True
    )
    return membership is not None and membership.role == "manager"


def require_restaurant_access(
    restaurant_id: str, current_user: User, db: Session
) -> bool:
    """The restaurant's panel: its owner, a platform admin, or an active manager.

    Every other staff role only clocks in and out; everything else runs through
    the restaurant's own panel. An ordinary staff member must not read or change
    bookings, guest records or tables. A worker's own clock, shifts and
    corrections check the membership instead
    (`get_restaurant_staff_membership`), which any active member passes.
    """
    from app.models.restaurant import Restaurant

    if current_user.role == "platform_admin":
        return True
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if _runs_the_restaurant(restaurant, current_user, db):
        return True
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN, detail="No access to this restaurant"
    )


def has_restaurant_access(restaurant_id: str, current_user: User, db: Session) -> bool:
    """`require_restaurant_access` as a yes/no, for a rule that differs for the panel's users."""
    try:
        return require_restaurant_access(restaurant_id, current_user, db)
    except HTTPException:
        return False


def require_operable_restaurant(
    restaurant_id: str, current_user: User, db: Session, *, management: bool = False
):
    """Access to the restaurant's panel, and the restaurant itself.

    Use on owner-side management writes. `management=True` names a change to
    the restaurant itself (its profile, settings and opening hours); today it
    admits the same people as the plain check: the owner, platform admins and
    active managers.
    """
    from app.models.restaurant import Restaurant

    if management:
        require_restaurant_management_access(restaurant_id, current_user, db)
    else:
        require_restaurant_access(restaurant_id, current_user, db)
    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    return restaurant


def get_restaurant_staff_membership(
    restaurant_id: str,
    user_id: str,
    db: Session,
    *,
    active_only: bool = True,
):
    from app.models.restaurant import RestaurantStaff

    q = db.query(RestaurantStaff).filter(
        RestaurantStaff.restaurant_id == restaurant_id,
        RestaurantStaff.user_id == user_id,
    )
    if active_only:
        q = q.filter(RestaurantStaff.is_active.is_(True))
    return q.first()


def require_restaurant_management_access(
    restaurant_id: str, current_user: User, db: Session
) -> bool:
    """
    Management-level access for restaurant operations:
    - platform_admin
    - restaurant owner
    - active staff member with role="manager"

    These are the same people `require_restaurant_access`
    admits. Both stay, because the routes name different intents: running the
    panel, and changing the restaurant itself.
    """
    from app.models.restaurant import Restaurant

    if current_user.role == "platform_admin":
        return True

    restaurant = db.get(Restaurant, restaurant_id)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    if _runs_the_restaurant(restaurant, current_user, db):
        return True

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Management access required for this action",
    )


def get_optional_user(
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials], Depends(_optional_bearer)
    ],
    db: Annotated[Session, Depends(get_db)],
    access_token: Annotated[Optional[str], Cookie()] = None,
) -> Optional[User]:
    """Returns the authenticated user or None — does not raise for missing auth."""
    token = credentials.credentials if credentials else access_token
    if not token:
        return None
    decoded = decode_token(token)
    if not decoded:
        return None
    user_id, token_version = decoded
    user = db.get(User, user_id)
    if not user or not user.is_active:
        return None
    if user.token_version != token_version:
        return None
    return user


def get_api_key(
    credentials: Annotated[
        Optional[HTTPAuthorizationCredentials], Depends(_optional_bearer)
    ],
    db: Annotated[Session, Depends(get_db)],
) -> AgentApiKey:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
        )
    key_hash = hashlib.sha256(credentials.credentials.encode()).hexdigest()
    key = (
        db.query(AgentApiKey)
        .filter(AgentApiKey.key_hash == key_hash, AgentApiKey.is_active.is_(True))
        .first()
    )
    if not key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API key",
        )
    key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return key


def get_current_takeaway_restaurant(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    """The current owner's TAKEAWAY ("takeaway") restaurant.

    Only the daily-menu and takeaway-order routers use this, and both are
    Takeaway features. It used to return the owner's first restaurant of ANY
    type, so an owner with a reservations restaurant as well could publish a
    menu to, or read orders from, the wrong one. Oldest first, so the answer is
    stable if an owner ever has two bars.

    Raises HTTPException(404) if the user owns no takeaway restaurant.
    """
    from app.models.restaurant import Restaurant

    restaurant = (
        db.query(Restaurant)
        .filter(
            Restaurant.owner_id == current_user.id,
            Restaurant.restaurant_type == "takeaway",
        )
        .order_by(Restaurant.created_at)
        .first()
    )
    if not restaurant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No takeaway restaurant found for current user",
        )
    return restaurant


# Typed convenience deps
CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[Optional[User], Depends(get_optional_user)]
DbSession = Annotated[Session, Depends(get_db)]
CurrentApiKey = Annotated[AgentApiKey, Depends(get_api_key)]
