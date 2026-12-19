from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field


class TableCreate(BaseModel):
    name: str
    min_capacity: int
    max_capacity: int
    zone: Optional[
        Literal["indoor", "outdoor", "terrace", "bar", "private", "other"]
    ] = None
    is_combinable: bool = False
    pos_x: Optional[float] = Field(default=None, ge=0, le=100)
    pos_y: Optional[float] = Field(default=None, ge=0, le=100)


class TableUpdate(BaseModel):
    name: Optional[str] = None
    min_capacity: Optional[int] = None
    max_capacity: Optional[int] = None
    zone: Optional[
        Literal["indoor", "outdoor", "terrace", "bar", "private", "other"]
    ] = None
    is_active: Optional[bool] = None
    is_combinable: Optional[bool] = None
    pos_x: Optional[float] = Field(default=None, ge=0, le=100)
    pos_y: Optional[float] = Field(default=None, ge=0, le=100)


class TableRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    name: str
    min_capacity: int
    max_capacity: int
    zone: Optional[str] = None
    pos_x: Optional[float] = None
    pos_y: Optional[float] = None
    is_active: bool
    is_combinable: bool
    created_at: datetime
    updated_at: datetime
