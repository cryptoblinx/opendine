import re
from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.phone import to_e164


def _validate_password_strength(v: str) -> str:
    if len(v) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not re.search(r"[A-Z]", v):
        raise ValueError("Password must contain at least one uppercase letter")
    if not re.search(r"[0-9]", v):
        raise ValueError("Password must contain at least one number")
    if not re.search(r"[^A-Za-z0-9]", v):
        raise ValueError("Password must contain at least one special character")
    return v


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None
    role: Literal["diner", "restaurant_admin"] = "diner"
    preferred_language: Literal["es", "en"] = "en"

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _validate_password_strength(v)

    @field_validator("phone")
    @classmethod
    def normalise_phone(cls, v: Optional[str]) -> Optional[str]:
        return to_e164(v)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        return _validate_password_strength(v)


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    preferred_language: Optional[Literal["es", "en"]] = None
    expo_push_token: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def normalise_phone(cls, v: Optional[str]) -> Optional[str]:
        return to_e164(v)


class PhoneCodeRequest(BaseModel):
    phone: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def normalise_phone(cls, v: Optional[str]) -> Optional[str]:
        return to_e164(v)


class PhoneCodeCheck(BaseModel):
    code: str = Field(pattern=r"^\d{4,10}$")


class UserRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    phone_verified: bool = False
    role: str
    avatar_url: Optional[str] = None
    preferred_language: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @model_validator(mode="before")
    @classmethod
    def derive_phone_verified(cls, data):
        if isinstance(data, dict) or not hasattr(data, "phone_verified_at"):
            return data
        return {
            **{name: getattr(data, name, None) for name in cls.model_fields},
            "phone_verified": data.phone_verified_at is not None,
        }


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class RegisterToken(Token):
    """A signup's answer: a Token, plus whether a phone code went out by SMS."""

    phone_code_sent: bool = False
