"""Pydantic schemas for WhatsApp concierge API responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class WhatsAppMessageRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    conversation_id: str
    role: str
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[str] = None
    tool_result: Optional[str] = None
    twilio_sid: Optional[str] = None
    created_at: datetime


class WhatsAppConversationRead(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    restaurant_id: str
    customer_phone: str
    user_id: Optional[str] = None
    reservation_id: Optional[str] = None
    status: str
    language: str
    started_at: datetime
    last_message_at: datetime
    resolved_at: Optional[datetime] = None


class WhatsAppConversationDetail(WhatsAppConversationRead):
    messages: list[WhatsAppMessageRead] = []
