from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from app.deps import CurrentUser, DbSession, require_role
from app.models.restaurant import Restaurant, RestaurantStaff
from app.models.support_ticket import SupportTicket, TicketMessage
from app.schemas.support_ticket import (
    SupportTicketRead,
    SupportTicketDetail,
    TicketCreate,
    MessageCreate,
    TicketUpdate,
)
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/support", tags=["support"])
admin_only = Depends(require_role("platform_admin"))


def _ticket_read(t: SupportTicket, db) -> dict:
    msg_count = (
        db.query(func.count(TicketMessage.id))
        .filter(TicketMessage.ticket_id == t.id)
        .scalar()
    )
    return {
        **{c.name: getattr(t, c.name) for c in t.__table__.columns},
        "restaurant_name": t.restaurant.name if t.restaurant else "",
        "message_count": msg_count,
    }


def _msg_read(m: TicketMessage) -> dict:
    return {
        **{c.name: getattr(m, c.name) for c in m.__table__.columns},
        "author_name": m.author.full_name if m.author else "",
    }


def _get_user_restaurant_ids(user_id, db) -> list:
    """The restaurants whose support tickets the user handles: owned or managed.

    Other staff only clock in and out, so a waiter no
    longer reads or opens the restaurant's tickets.
    """
    owned = db.query(Restaurant.id).filter(Restaurant.owner_id == user_id).all()
    managed = (
        db.query(RestaurantStaff.restaurant_id)
        .filter(
            RestaurantStaff.user_id == user_id,
            RestaurantStaff.is_active == True,  # noqa: E712
            RestaurantStaff.role == "manager",
        )
        .all()
    )
    return [r.id for r in owned] + [r.restaurant_id for r in managed]


# ── Restaurant owner endpoints ──────────────────────────────────────────────


@router.post("/tickets", response_model=SupportTicketRead)
def create_ticket(payload: TicketCreate, current_user: CurrentUser, db: DbSession):
    restaurant_ids = _get_user_restaurant_ids(current_user.id, db)
    if not restaurant_ids:
        raise HTTPException(
            status_code=403, detail="No restaurant associated with your account"
        )
    ticket = SupportTicket(
        restaurant_id=str(restaurant_ids[0]),
        created_by_id=str(current_user.id),
        subject=payload.subject,
        priority=payload.priority,
    )
    db.add(ticket)
    db.flush()
    msg = TicketMessage(
        ticket_id=str(ticket.id), author_id=str(current_user.id), body=payload.body
    )
    db.add(msg)
    db.commit()
    db.refresh(ticket)
    return _ticket_read(ticket, db)


@router.get("/tickets", response_model=PaginatedResponse[SupportTicketRead])
def list_my_tickets(
    current_user: CurrentUser,
    db: DbSession,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    restaurant_ids = _get_user_restaurant_ids(current_user.id, db)
    q = (
        db.query(SupportTicket)
        .filter(SupportTicket.restaurant_id.in_([str(r) for r in restaurant_ids]))
        .order_by(SupportTicket.updated_at.desc())
    )
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return PaginatedResponse(
        items=[_ticket_read(t, db) for t in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.get("/tickets/{ticket_id}", response_model=SupportTicketDetail)
def get_ticket(ticket_id: str, current_user: CurrentUser, db: DbSession):
    t = db.get(SupportTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    restaurant_ids = [str(r) for r in _get_user_restaurant_ids(current_user.id, db)]
    is_admin = current_user.role == "platform_admin"
    if t.restaurant_id not in restaurant_ids and not is_admin:
        raise HTTPException(status_code=403, detail="Not authorized")
    messages = t.messages if is_admin else [m for m in t.messages if not m.is_internal]
    return {**_ticket_read(t, db), "messages": [_msg_read(m) for m in messages]}


@router.post("/tickets/{ticket_id}/messages", response_model=SupportTicketDetail)
def add_message(
    ticket_id: str, payload: MessageCreate, current_user: CurrentUser, db: DbSession
):
    t = db.get(SupportTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    restaurant_ids = [str(r) for r in _get_user_restaurant_ids(current_user.id, db)]
    is_admin = current_user.role == "platform_admin"
    if t.restaurant_id not in restaurant_ids and not is_admin:
        raise HTTPException(status_code=403, detail="Not authorized")
    if payload.is_internal and not is_admin:
        raise HTTPException(
            status_code=403, detail="Only admins can post internal notes"
        )
    msg = TicketMessage(
        ticket_id=str(t.id),
        author_id=str(current_user.id),
        body=payload.body,
        is_internal=payload.is_internal,
    )
    db.add(msg)
    if is_admin and t.status == "open":
        t.status = "in_progress"
    db.commit()
    db.refresh(t)
    messages = t.messages if is_admin else [m for m in t.messages if not m.is_internal]
    return {**_ticket_read(t, db), "messages": [_msg_read(m) for m in messages]}


# ── Platform admin endpoints ─────────────────────────────────────────────────


@router.get(
    "/admin/tickets",
    response_model=PaginatedResponse[SupportTicketRead],
    dependencies=[admin_only],
)
def admin_list_tickets(
    db: DbSession,
    status: str | None = None,
    priority: str | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    q = db.query(SupportTicket).order_by(SupportTicket.updated_at.desc())
    if status:
        q = q.filter(SupportTicket.status == status)
    if priority:
        q = q.filter(SupportTicket.priority == priority)
    total = q.count()
    items = q.offset((page - 1) * size).limit(size).all()
    return PaginatedResponse(
        items=[_ticket_read(t, db) for t in items],
        total=total,
        page=page,
        size=size,
        pages=(total + size - 1) // size,
    )


@router.patch(
    "/admin/tickets/{ticket_id}",
    response_model=SupportTicketRead,
    dependencies=[admin_only],
)
def admin_update_ticket(ticket_id: str, payload: TicketUpdate, db: DbSession):
    t = db.get(SupportTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Ticket not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(t, field, value)
    db.commit()
    db.refresh(t)
    return _ticket_read(t, db)
