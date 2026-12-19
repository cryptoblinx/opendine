"""One-step signup for takeaway bar owners: creates user + restaurant atomically."""

from fastapi import APIRouter, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import settings
from app.core.limiter import limiter
from app.core.phone import is_reserved_email
from app.core.security import hash_password, create_access_token
from app.deps import DbSession
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.restaurant import TaxId
from app.schemas.user import Token, UserRead
from app.services.restaurant_service import make_unique_slug

router = APIRouter(prefix="/takeaway", tags=["takeaway-auth"])

_COOKIE_NAME = "access_token"
_COOKIE_MAX_AGE = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


class TakeawaySignupRequest(BaseModel):
    business_name: str = Field(..., min_length=1, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8)
    tax_id: TaxId | None = None
    phone: str | None = None
    neighborhood: str | None = None


@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
@limiter.limit("3/minute")
def takeaway_signup(
    request: Request, payload: TakeawaySignupRequest, response: Response, db: DbSession
):
    """Create restaurant_admin user + takeaway restaurant in one step."""
    if is_reserved_email(payload.email):
        raise HTTPException(
            status_code=400, detail="This email cannot be used. Please use another one."
        )
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="This email is already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role="restaurant_admin",
        is_active=True,
    )
    db.add(user)
    db.flush()

    slug = make_unique_slug(db, payload.business_name)
    restaurant = Restaurant(
        owner_id=user.id,
        slug=slug,
        name=payload.business_name,
        cuisine_type="other",
        price_range=1,
        address="",
        city="",
        postal_code="",
        tax_id=payload.tax_id,
        neighborhood=payload.neighborhood,
        approval_status="approved",
        restaurant_type="takeaway",
    )
    db.add(restaurant)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, token_version=user.token_version)
    response.set_cookie(
        key=_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=_COOKIE_MAX_AGE,
        path="/",
    )
    return Token(access_token=token, user=UserRead.model_validate(user))
