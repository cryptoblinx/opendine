"""Guests who book on the public widget without an account.

Each guest booking gets its own user row so the panel, the host board and the
notifications keep reading `reservation.user` as they always have. That row is
not an account: its password is unusable, its email is in a reserved domain,
and the email the guest typed (if any) lives in `contact_email`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.core.phone import GUEST_EMAIL_DOMAIN, is_reserved_email

if TYPE_CHECKING:
    from app.models.user import User

# Marks a web guest's row; it is also a password no login can match (a login
# checks a bcrypt hash, and this is not one). Distinct from the concierge's
# "!whatsapp_ghost" on purpose: a typed phone proves nothing, so a guest row
# must never be taken as the owner of a WhatsApp number.
WEB_GUEST_PASSWORD = "!web_guest"

# Guest rows use `<uuid>@GUEST_EMAIL_DOMAIN`, a domain no signup may take.
__all__ = [
    "GUEST_EMAIL_DOMAIN",
    "WEB_GUEST_PASSWORD",
    "email_recipient",
    "is_web_guest",
]


def is_web_guest(user: "User | None") -> bool:
    return user is not None and user.hashed_password == WEB_GUEST_PASSWORD


def email_recipient(user: "User | None") -> str | None:
    """Where an email to this diner goes, or None when nowhere.

    A guest's email is the one they typed. A placeholder address (a guest's or
    a concierge placeholder's) is never written to.
    """
    if user is None:
        return None
    if is_web_guest(user):
        return user.contact_email or None
    if not user.email or is_reserved_email(user.email):
        return None
    return user.email
