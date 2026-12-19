from datetime import datetime, timedelta, timezone
from typing import Optional, Any
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """False for a wrong password, and for a stored value that is no hash at
    all: the placeholder rows' markers ("!whatsapp_ghost", "!web_guest"), which
    passlib refuses to identify. Before, a login against one answered 500."""
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError:  # passlib's UnknownHashError is a ValueError
        return False


def create_access_token(
    subject: Any,
    token_version: int = 0,
    expires_delta: Optional[timedelta] = None,
) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(subject),
        "ver": token_version,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


GUEST_RESERVATION_TOKEN_TYPE = "guest_reservation"


def create_guest_reservation_token(reservation: Any) -> str:
    """The private link a guest uses to see and cancel one booking.

    It carries a "type", so decode_token never takes it for a session, and it
    expires at the end of the day after the booking (UTC midnight two days on).
    """
    expires_on = reservation.reservation_date + timedelta(days=2)
    payload = {
        "sub": str(reservation.id),
        "type": GUEST_RESERVATION_TOKEN_TYPE,
        "exp": datetime(
            expires_on.year, expires_on.month, expires_on.day, tzinfo=timezone.utc
        ),
        "iat": datetime.now(timezone.utc),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def read_guest_reservation_token(token: str) -> Optional[str]:
    """The reservation id in a valid, unexpired guest link, or None."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
    except JWTError:
        return None
    if payload.get("type") != GUEST_RESERVATION_TOKEN_TYPE:
        return None
    sub = payload.get("sub")
    return sub if isinstance(sub, str) and sub else None


def decode_token(token: str) -> Optional[tuple[str, int]]:
    """Returns (user_id, token_version) for a session token, or None if invalid.

    Session tokens are the ones create_access_token makes: no "type" claim and
    always a "ver". Every other token signed with the same key carries a "type"
    (a password-reset link has "password_reset"), so it never opens a session.
    """
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        if "type" in payload:
            return None
        sub = payload.get("sub")
        ver = payload.get("ver")
        if not sub or ver is None:
            return None
        return sub, int(ver)
    except JWTError:
        return None
