from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.support_ticket import TicketStatus, TicketPriority


class TicketMessageRead(BaseModel):
    id: str
    ticket_id: str
    author_id: str
    author_name: str
    body: str
    is_internal: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SupportTicketRead(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    created_by_id: str
    assigned_to_id: Optional[str]
    subject: str
    status: TicketStatus
    priority: TicketPriority
    created_at: datetime
    updated_at: datetime
    message_count: int

    model_config = {"from_attributes": True}


class SupportTicketDetail(SupportTicketRead):
    messages: list[TicketMessageRead]


class TicketCreate(BaseModel):
    subject: str
    body: str
    priority: TicketPriority = TicketPriority.normal


class MessageCreate(BaseModel):
    body: str
    is_internal: bool = False


class TicketUpdate(BaseModel):
    status: Optional[TicketStatus] = None
    priority: Optional[TicketPriority] = None
    assigned_to_id: Optional[str] = None
