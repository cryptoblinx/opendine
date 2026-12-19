"""Requests and replies of the public guest-booking endpoints."""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, field_validator

from app.core.phone import is_reserved_email, to_e164
from app.schemas.reservation import ReservationCreate

GUEST_NAME_MIN = 2
GUEST_NAME_MAX = 120
SPECIAL_REQUESTS_MAX = 500

# Deliberately plain: one @, something on each side, a dot in the domain, no
# spaces. The confirmation is the real check of whether it arrives.
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

_EMAIL_LOCALES = ("es", "en")


class GuestReservationCreate(ReservationCreate):
    """A booking from the public widget by someone without an account."""

    guest_name: str
    guest_phone: str
    guest_email: Optional[str] = None
    privacy_accepted: Literal[True]
    locale: Optional[str] = None

    @field_validator("source")
    @classmethod
    def no_source(cls, v):
        # The guest path always books as "web"; the field is ignored.
        return None

    @field_validator("guest_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        if _CONTROL.search(v):
            raise ValueError("Enter the name on a single line")
        name = " ".join(v.split())
        if len(name) < GUEST_NAME_MIN:
            raise ValueError("Enter your name")
        if len(name) > GUEST_NAME_MAX:
            raise ValueError("The name is too long")
        return name

    @field_validator("guest_phone")
    @classmethod
    def clean_phone(cls, v: str) -> str:
        phone = to_e164(v)  # raises "Invalid phone number"
        if phone is None:
            raise ValueError("Invalid phone number")
        return phone

    @field_validator("guest_email")
    @classmethod
    def clean_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        email = v.strip()
        if len(email) > 255 or not _EMAIL.fullmatch(email):
            raise ValueError("Invalid email")
        if is_reserved_email(email):
            raise ValueError("Invalid email")
        return email

    @field_validator("special_requests")
    @classmethod
    def clean_requests(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return v.strip()[:SPECIAL_REQUESTS_MAX]

    @field_validator("notes")
    @classmethod
    def no_notes(cls, v):
        # Notes are the restaurant's own; a guest writes special_requests.
        return None

    @field_validator("locale")
    @classmethod
    def email_locale(cls, v: Optional[str]) -> str:
        return v if v in _EMAIL_LOCALES else "en"


class GuestReservationCreated(BaseModel):
    id: str
    restaurant_name: str
    reservation_date: date
    reservation_start: str
    party_size: int
    status: str
    guest_name: str
    has_email: bool


class GuestReservationToken(BaseModel):
    token: str


class GuestReservationView(BaseModel):
    id: str
    restaurant_name: str
    restaurant_slug: str
    restaurant_phone: Optional[str] = None
    reservation_date: date
    reservation_start: str
    party_size: int
    status: str
    guest_name: str
    can_cancel: bool
