import asyncio
import logging
import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, Response, status
from jose import JWTError, jwt

from app.core.config import settings
from app.core.limiter import limiter
from app.core.phone import is_reserved_email, to_e164
from app.core.security import create_access_token, hash_password, verify_password
from app.deps import CurrentUser, DbSession
from app.models.user import User
from app.schemas.user import (
    ForgotPasswordRequest,
    PhoneCodeCheck,
    PhoneCodeRequest,
    RegisterToken,
    ResetPasswordRequest,
    Token,
    UserCreate,
    UserLogin,
    UserRead,
    UserUpdate,
)
from app.services import twilio_verify
from app.services.email_service import email_password_reset
from app.services.phone_identity import confirm_phone

logger = logging.getLogger(__name__)

_MAX_FAILED_ATTEMPTS = 10
_LOCKOUT_MINUTES = 15

router = APIRouter(prefix="/auth", tags=["auth"])
PASSWORD_RESET_EXPIRE_MINUTES = 30

_PHONE_CODES_PER_DAY = 5
_PHONE_CODE_WINDOW = timedelta(hours=24)
_VERIFY_UNAVAILABLE = "SMS verification is not available right now."
_VERIFY_COUNTRY_REFUSED = (
    "For now we only verify phone numbers from supported countries."
)
_TOO_MANY_ATTEMPTS = "Too many attempts. Please try again later."
_INVALID_PHONE = "Invalid phone number"

_COOKIE_NAME = "access_token"
_COOKIE_MAX_AGE = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60


def _set_auth_cookie(response: Response, token: str) -> None:
    # SameSite=None is required when the frontend (app.example.com) and
    # the API (api.example.net) are on different eTLD+1 domains.
    # SameSite=None must always be paired with Secure=True.
    response.set_cookie(
        key=_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=_COOKIE_MAX_AGE,
        path="/",
    )


def _create_reset_token(user_id: str, token_version: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "type": "password_reset",
        # A reset bumps token_version, so the link stops working once used.
        "ver": token_version,
        "exp": now + timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES),
        "iat": now,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _decode_reset_token(token: str) -> tuple[str, int] | None:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        return None
    if payload.get("type") != "password_reset":
        return None
    subject = payload.get("sub")
    version = payload.get("ver")
    if not isinstance(subject, str) or not isinstance(version, int):
        return None
    return subject, version


@router.post(
    "/register", response_model=RegisterToken, status_code=status.HTTP_201_CREATED
)
@limiter.limit("3/minute")
def register(request: Request, response: Response, payload: UserCreate, db: DbSession):
    if payload.role == "restaurant_admin" and not settings.OWNER_SELF_SIGNUP_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant owner sign-up is disabled. Ask a platform administrator for an account.",
        )
    if is_reserved_email(payload.email):
        raise HTTPException(400, "This email cannot be used. Please use another one.")
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.role,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    phone_code_sent = _send_code_after_signup(db, user)
    token = create_access_token(user.id, token_version=user.token_version)
    _set_auth_cookie(response, token)
    return RegisterToken(
        access_token=token,
        user=UserRead.model_validate(user),
        phone_code_sent=phone_code_sent,
    )


def _send_code_after_signup(db: DbSession, user: User) -> bool:
    """Best effort: the account works without a verified phone.

    True only when a code really went out, so the web offers the code step
    only then. Only diners can verify a phone, so only they are texted.
    """
    if (
        user.role != "diner"
        or not user.phone
        or not twilio_verify.is_configured()
        or not twilio_verify.country_allowed(user.phone)
    ):
        return False
    try:
        _send_verification_code(db, user)
    except Exception:
        # The account is committed; drop the half-written send window.
        db.rollback()
        logger.warning("Could not send a phone code at signup for user %s", user.id)
        return False
    return True


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
def login(request: Request, response: Response, payload: UserLogin, db: DbSession):
    user = db.query(User).filter(User.email == payload.email).first()

    # Account lockout check
    if user and user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=429,
            detail=f"Account temporarily locked. Try again after {user.locked_until.strftime('%H:%M')} UTC.",
        )

    if not user or not verify_password(payload.password, user.hashed_password):
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= _MAX_FAILED_ATTEMPTS:
                user.locked_until = datetime.now(timezone.utc) + timedelta(
                    minutes=_LOCKOUT_MINUTES
                )
                user.failed_login_attempts = 0
                logger.warning("Account locked after failed attempts: %s", user.email)
            db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")

    # Reset failed attempts on successful login
    if user.failed_login_attempts > 0:
        user.failed_login_attempts = 0
        user.locked_until = None

    token = create_access_token(user.id, token_version=user.token_version)
    db.commit()
    _set_auth_cookie(response, token)
    return Token(access_token=token, user=UserRead.model_validate(user))


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(response: Response):
    response.delete_cookie(_COOKIE_NAME, path="/", samesite="none", secure=True)
    return {"message": "Logged out"}


@router.get("/me", response_model=UserRead)
def get_me(current_user: CurrentUser):
    return current_user


@router.patch("/me", response_model=UserRead)
def update_me(payload: UserUpdate, current_user: CurrentUser, db: DbSession):
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user


def _as_utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _as_http_error(error: twilio_verify.VerifyError) -> HTTPException:
    if isinstance(error, twilio_verify.VerifyRateLimited):
        return HTTPException(status_code=429, detail=_TOO_MANY_ATTEMPTS)
    if isinstance(error, twilio_verify.InvalidPhone):
        return HTTPException(status_code=422, detail=_INVALID_PHONE)
    return HTTPException(status_code=503, detail=_VERIFY_UNAVAILABLE)


def _send_verification_code(db: DbSession, user: User) -> None:
    """Send `user` a code at their stored phone, within the daily cap.

    Only a send that reaches Twilio counts toward the cap: a refusal before it
    (Verify unconfigured, a country the platform doesn't text) or a Twilio failure
    leaves the diner's sends alone.
    """
    if not twilio_verify.is_configured():
        raise HTTPException(status_code=503, detail=_VERIFY_UNAVAILABLE)
    if not twilio_verify.country_allowed(user.phone):
        raise HTTPException(status_code=422, detail=_VERIFY_COUNTRY_REFUSED)
    now = datetime.now(timezone.utc)
    started = user.phone_code_window_started_at
    if started is None or now - _as_utc(started) > _PHONE_CODE_WINDOW:
        user.phone_code_sends = 0
        user.phone_code_window_started_at = now
    if user.phone_code_sends >= _PHONE_CODES_PER_DAY:
        raise HTTPException(status_code=429, detail=_TOO_MANY_ATTEMPTS)
    try:
        twilio_verify.send_code(user.phone, user.preferred_language)
    except twilio_verify.VerifyError as error:
        raise _as_http_error(error) from None
    user.phone_code_sends += 1
    db.commit()


def _phone_to_verify(db: DbSession, user: User, requested: str | None) -> str:
    """The number a code goes to: a newly given one, else the stored one.

    A new number replaces the stored one (which clears its verification); a
    legacy stored number that was never normalised is saved in E.164.
    """
    try:
        phone = requested if requested is not None else to_e164(user.phone)
    except ValueError:
        raise HTTPException(status_code=422, detail=_INVALID_PHONE) from None
    if phone is None:
        raise HTTPException(status_code=400, detail="Add your phone number first")
    if phone != user.phone:
        user.phone = phone
        db.commit()
    return phone


def _require_diner(user: User) -> None:
    """Only a diner's phone is a concierge identity, so only diners verify one."""
    if user.role != "diner":
        raise HTTPException(status_code=403, detail="Only for diner accounts.")


@router.post("/phone/send-code", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("3/minute")
def send_phone_code(
    request: Request,
    payload: PhoneCodeRequest,
    current_user: CurrentUser,
    db: DbSession,
):
    _require_diner(current_user)
    if not twilio_verify.is_configured():
        raise HTTPException(status_code=503, detail=_VERIFY_UNAVAILABLE)
    _phone_to_verify(db, current_user, payload.phone)
    _send_verification_code(db, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/phone/verify", response_model=UserRead)
@limiter.limit("10/minute")
def verify_phone(
    request: Request, payload: PhoneCodeCheck, current_user: CurrentUser, db: DbSession
):
    _require_diner(current_user)
    if not twilio_verify.is_configured():
        raise HTTPException(status_code=503, detail=_VERIFY_UNAVAILABLE)
    # The number the code is checked against. The Twilio call can take seconds,
    # and another request may change the account's phone meanwhile.
    checked = current_user.phone
    if not checked:
        raise HTTPException(status_code=400, detail="Add your phone number first")
    try:
        approved = twilio_verify.code_is_valid(checked, payload.code)
    except twilio_verify.VerifyError as error:
        raise _as_http_error(error) from None
    if not approved:
        raise HTTPException(status_code=400, detail="Incorrect or expired code")
    # Re-read and lock the row: a phone changed during the check must not end
    # up verified, and no change can land between this read and the commit.
    user = (
        db.query(User)
        .filter(User.id == current_user.id)
        .with_for_update()
        .populate_existing()
        .one()
    )
    if user.phone != checked:
        raise HTTPException(
            status_code=409, detail="Your phone number has changed. Request a new code."
        )
    confirm_phone(db, user, checked)
    db.commit()
    db.refresh(user)
    return UserRead.model_validate(user)


@router.post("/forgot-password", status_code=status.HTTP_200_OK)
@limiter.limit("3/minute")
async def forgot_password(
    request: Request, payload: ForgotPasswordRequest, db: DbSession
):
    # A placeholder address (concierge or web guest) is no one's mailbox, and a
    # password set through it would turn a guest row into a login.
    user = (
        None
        if is_reserved_email(payload.email)
        else db.query(User).filter(User.email == payload.email).first()
    )
    if user and user.is_active:
        reset_token = _create_reset_token(user.id, user.token_version)
        reset_url = (
            f"{settings.PUBLIC_URL.rstrip('/')}/reset-password?token={reset_token}"
        )
        email_password_reset(
            user.email, reset_url, getattr(user, "preferred_language", "en")
        )
        logger.info("Password reset requested for user %s", user.id)
    else:
        # Equalize response time regardless of whether email exists (timing-based enumeration)
        await asyncio.sleep(random.uniform(0.05, 0.15))
    return {"message": "If an account exists, a reset link has been sent"}


@router.post("/reset-password", status_code=status.HTTP_200_OK)
@limiter.limit("5/minute")
def reset_password(request: Request, payload: ResetPasswordRequest, db: DbSession):
    decoded = _decode_reset_token(payload.token)
    if not decoded:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    user_id, token_version = decoded

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="Invalid reset request")
    if user.token_version != token_version:
        # The link was already used: a reset bumps token_version.
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1  # invalidate all existing sessions
    user.failed_login_attempts = 0
    user.locked_until = None
    db.commit()
    return {"message": "Password updated successfully"}
