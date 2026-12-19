from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator


class ReviewCreate(BaseModel):
    rating: int
    comment: Optional[str] = None
    reservation_id: Optional[str] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: int) -> int:
        if v < 1 or v > 5:
            raise ValueError("Rating must be between 1 and 5")
        return v


class ReviewUpdate(BaseModel):
    rating: Optional[int] = None
    comment: Optional[str] = None
    is_visible: Optional[bool] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and (v < 1 or v > 5):
            raise ValueError("Rating must be between 1 and 5")
        return v


class ReviewRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    user_id: str
    reservation_id: Optional[str] = None
    rating: int
    comment: Optional[str] = None
    is_visible: bool
    created_at: datetime
    updated_at: datetime
