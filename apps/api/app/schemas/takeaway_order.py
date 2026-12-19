from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field


class TakeawayOrderItemCreate(BaseModel):
    menu_item_id: str
    quantity: int = Field(..., gt=0, le=50)


class TakeawayOrderCreate(BaseModel):
    menu_id: str
    customer_name: str = Field(..., min_length=1, max_length=255)
    customer_phone: str | None = Field(None, max_length=30)
    pickup_time: str | None = Field(None, pattern=r"^\d{2}:\d{2}$")
    notes: str | None = Field(None, max_length=500)
    items: list[TakeawayOrderItemCreate] = Field(..., min_length=1, max_length=50)


class TakeawayOrderItemResponse(BaseModel):
    id: str
    menu_item_id: str
    name: str
    quantity: int
    unit_price: Decimal

    model_config = {"from_attributes": True}


class TakeawayOrderResponse(BaseModel):
    id: str
    order_number: str
    customer_name: str
    customer_phone: str | None
    pickup_time: str | None
    total_price: Decimal
    payment_status: str
    status: str
    notes: str | None
    created_at: datetime
    items: list[TakeawayOrderItemResponse]

    model_config = {"from_attributes": True}


class TakeawayOrderCheckoutResponse(BaseModel):
    order: TakeawayOrderResponse
    checkout_url: str | None


class TakeawayOrderStatusResponse(BaseModel):
    """Slim, public-safe view for the customer confirmation page."""

    order_number: str
    customer_name: str
    total_price: Decimal
    payment_status: str
    status: str

    model_config = {"from_attributes": True}


class TakeawayOrderStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(pending|ready|picked_up|cancelled)$")
