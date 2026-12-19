"""
Tool implementations for the WhatsApp AI Concierge.

Each function wraps existing platform services (availability, reservation, etc.)
and returns a dict that Claude can use as a tool_result.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy.orm import Session

from app.core.timezone import restaurant_today
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.schemas.reservation import ReservationCreate
from app.services.availability import compute_availability
from app.services.phone_identity import WHATSAPP_PLACEHOLDER_PASSWORD
from app.services.reservation import (
    cancel_reservation,
    create_reservation,
    reschedule_reservation,
    restaurant_accepts_reservations,
)

logger = logging.getLogger(__name__)

# ─── Claude tool definitions ────────────────────────────────────────────────

ZONE_PROPERTY = {
    "type": "string",
    "enum": ["indoor", "outdoor", "terrace", "bar", "private", "other"],
    "description": (
        "Seating zone the customer chose. Only when the restaurant info lists "
        "zones the customer can choose; leave it out if they don't mind."
    ),
}

TOOLS = [
    {
        "name": "check_availability",
        "description": (
            "Check available reservation time slots for the restaurant on a specific date and party size. "
            "Returns a list of available times."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                "party_size": {
                    "type": "integer",
                    "description": "Number of guests (1-20)",
                },
                "preferred_time": {
                    "type": "string",
                    "description": "Preferred time in HH:MM format (optional, used to sort results by proximity)",
                },
                "zone": ZONE_PROPERTY,
            },
            "required": ["date", "party_size"],
        },
    },
    {
        "name": "create_reservation",
        "description": (
            "Book a reservation at the restaurant for the customer. Only call this "
            "once the customer has seen the full details (name, date, time, party "
            "size) and has said yes to them."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                "time": {"type": "string", "description": "Time in HH:MM format"},
                "party_size": {
                    "type": "integer",
                    "description": "Number of guests (1-20)",
                },
                "guest_name": {
                    "type": "string",
                    "description": (
                        "The name the booking is under, as the customer gave it "
                        "(e.g. 'Laura Martínez'). Ask for it before booking if you "
                        "do not have it; never invent one."
                    ),
                },
                "customer_confirmed": {
                    "type": "boolean",
                    "description": (
                        "True only if you have already shown the customer the exact "
                        "booking details (name, date, time, party size) and they "
                        "answered yes to THOSE details. A time they merely asked "
                        "about, picked from a list, or that you have not repeated "
                        "back is NOT a confirmation. If you have not asked yet, "
                        "do not call this tool: summarise the booking and ask first."
                    ),
                },
                "special_requests": {
                    "type": "string",
                    "description": "Any special requests (dietary needs, occasion, seating preference)",
                },
                "zone": ZONE_PROPERTY,
            },
            "required": [
                "date",
                "time",
                "party_size",
                "guest_name",
                "customer_confirmed",
            ],
        },
    },
    {
        "name": "cancel_reservation",
        "description": (
            "Cancel an existing reservation. If reservation_id is not provided, "
            "cancels the customer's most recent upcoming reservation at this restaurant."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reservation_id": {
                    "type": "string",
                    "description": "Specific reservation ID to cancel (optional)",
                },
            },
        },
    },
    {
        "name": "modify_reservation",
        "description": (
            "Modify an existing reservation by changing the date, time, or party size. "
            "Internally cancels the old reservation and creates a new one."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reservation_id": {
                    "type": "string",
                    "description": "Reservation ID to modify (optional)",
                },
                "new_date": {
                    "type": "string",
                    "description": "New date in YYYY-MM-DD format (optional)",
                },
                "new_time": {
                    "type": "string",
                    "description": "New time in HH:MM format (optional)",
                },
                "new_party_size": {
                    "type": "integer",
                    "description": "New party size (optional)",
                },
                "special_requests": {
                    "type": "string",
                    "description": "Updated special requests (optional)",
                },
            },
        },
    },
    {
        "name": "get_restaurant_info",
        "description": "Get information about the restaurant (hours, address, policies, cuisine type).",
        "input_schema": {
            "type": "object",
            "properties": {
                "info_type": {
                    "type": "string",
                    "enum": ["hours", "address", "policies", "cuisine", "general"],
                    "description": "What type of information to retrieve",
                },
            },
            "required": ["info_type"],
        },
    },
    {
        "name": "get_my_reservations",
        "description": "Get the customer's upcoming reservations at this restaurant.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "escalate_to_staff",
        "description": (
            "Escalate the conversation to restaurant staff when the request cannot be handled automatically "
            "or the customer explicitly asks to speak to a person."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Why this needs human attention",
                },
            },
            "required": ["reason"],
        },
    },
]

# Only offered on a phone call. The chat has no call to hang up, and a tool it
# can never use is tokens on every request plus a way to go wrong.
END_CALL_TOOL = {
    "name": "end_call",
    "description": (
        "Hang up. Call this ONLY after you have said goodbye in the same turn, "
        "once the customer's request is finished and there is nothing left to "
        "do — the booking is confirmed, the question is answered, or they said "
        "goodbye. Never call it while anything is still pending."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "reason": {
                "type": "string",
                "description": "Why the call is over, in a few words",
            },
        },
        "required": ["reason"],
    },
}


# Also voice only. On a bilingual call the customer may say "English" and the
# model answers in English — it has always been able to — but Twilio may still
# be listening in the previous language and speaking with its voice, so it reads
# English with the wrong accent. Twilio reports the language IT detected, which
# is no use when its ears are set to the wrong one. The model knows, so it says.
SWITCH_LANGUAGE_TOOL = {
    "name": "switch_language",
    "description": (
        "Switch the language of the call. Call this the moment you realise the "
        "customer is speaking, or has asked for, a language other than the one "
        "in use — BEFORE you reply in it. Until you do, you are heard and "
        "spoken in the previous language."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "language": {
                "type": "string",
                "description": (
                    "BCP-47 code, e.g. en-US, en-GB, fr-FR, de-DE, it-IT, "
                    "pt-PT, pt-BR, gl-ES, eu-ES, nl-NL, ru-RU, zh-CN, "
                    "ja-JP, ar-XA, es-ES"
                ),
            },
        },
        "required": ["language"],
    },
}


def tools_for(source: str) -> list[dict]:
    """The tool list for a channel."""
    if source == "voice":
        return [*TOOLS, END_CALL_TOOL, SWITCH_LANGUAGE_TOOL]
    return TOOLS


DAY_NAMES = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


# ─── Tool implementations ───────────────────────────────────────────────────


def tool_check_availability(
    db: Session,
    restaurant: Restaurant,
    date_str: str,
    party_size: int,
    preferred_time: str | None = None,
    zone: str | None = None,
) -> dict:
    try:
        target_date = date.fromisoformat(date_str)
    except ValueError:
        return {"error": f"Invalid date format: {date_str}. Use YYYY-MM-DD."}

    if target_date < restaurant_today(restaurant):
        return {"error": "Cannot check availability for past dates."}

    if party_size < 1 or party_size > 20:
        return {"error": "Party size must be between 1 and 20."}

    # Ask the same question booking asks, before offering anything. Otherwise a
    # suspended or lapsed restaurant has free slots right up to the moment the
    # booking is refused: a time offered, a name taken, an explicit yes, and only
    # then "not accepting reservations".
    if not restaurant_accepts_reservations(restaurant):
        return {
            "available": False,
            "error": (
                "This restaurant is not accepting reservations right now. Tell "
                "the customer honestly, offer to take a message, and do not "
                "offer any time."
            ),
        }

    result = compute_availability(db, restaurant, target_date, party_size, zone=zone)
    available_slots = [s for s in result.slots if s.available]

    if not available_slots:
        return {
            "available": False,
            "message": f"No availability on {date_str} for {party_size} guests.",
            "suggested_alternatives": result.suggested_alternatives,
        }

    # Sort by proximity to preferred time if given
    slot_times = [s.time for s in available_slots]
    if preferred_time:
        try:
            pref_mins = int(preferred_time.split(":")[0]) * 60 + int(
                preferred_time.split(":")[1]
            )
            slot_times.sort(
                key=lambda t: abs(
                    int(t.split(":")[0]) * 60 + int(t.split(":")[1]) - pref_mins
                )
            )
        except (ValueError, IndexError):
            pass

    return {
        "available": True,
        "date": date_str,
        "party_size": party_size,
        "available_times": slot_times[:10],  # limit to 10 most relevant
        "total_slots": len(available_slots),
    }


GUEST_NAME_MAX = 120


def is_whatsapp_placeholder(user: User) -> bool:
    return user.hashed_password == WHATSAPP_PLACEHOLDER_PASSWORD


def clean_guest_name(raw: str | None) -> str | None:
    """Collapse whitespace and cap the length; None when nothing usable is left."""
    if not raw:
        return None
    name = " ".join(str(raw).split())[:GUEST_NAME_MAX].strip()
    return name or None


def tool_create_reservation(
    db: Session,
    restaurant: Restaurant,
    user: User,
    date_str: str,
    time_str: str,
    party_size: int,
    special_requests: str | None = None,
    guest_name: str | None = None,
    customer_confirmed: bool | None = None,
    source: str = "whatsapp",
    zone: str | None = None,
) -> dict:
    """Book a table for the concierge.

    `source` is the channel the booking came in on — "whatsapp" when it was
    typed, "voice" when the concierge answered the phone. Kept apart from the
    existing "phone", which means a human took the call and typed it in.
    """
    name = clean_guest_name(guest_name)
    if not name:
        # A tool error the model reads and acts on: it asks the diner, then retries.
        return {
            "error": (
                "Missing guest_name. Ask the customer which name the booking should "
                "be under, then call create_reservation again with guest_name."
            )
        }

    # A table is held and the restaurant's staff act on it, so the diner has to
    # have said yes to the actual details first. Asking about a time, or picking
    # one off a list of free slots, is not a yes.
    if customer_confirmed is not True:
        return {
            "error": (
                "Not booked: the customer has not confirmed yet. Send them the "
                f"details — {name}, {date_str}, {time_str}, {party_size} "
                "people — ask them to confirm, and only call create_reservation "
                "again with customer_confirmed=true once they say yes."
            )
        }

    try:
        target_date = date.fromisoformat(date_str)
    except ValueError:
        return {"error": f"Invalid date format: {date_str}. Use YYYY-MM-DD."}

    if target_date < restaurant_today(restaurant):
        return {"error": "Cannot book reservations in the past."}

    active_count = (
        db.query(Reservation)
        .filter(
            Reservation.restaurant_id == restaurant.id,
            Reservation.user_id == user.id,
            Reservation.status.in_(["pending", "confirmed"]),
            Reservation.reservation_date >= restaurant_today(restaurant),
        )
        .count()
    )
    if active_count >= 3:
        return {
            "error": "You already have 3 active reservations at this restaurant. Cancel one before making a new one."
        }

    # Staff see a booking under its user's name. A diner first seen on WhatsApp
    # is a placeholder account called "WhatsApp Guest", so every WhatsApp
    # booking would read "WhatsApp Guest" in the panel, with the real name
    # buried in special_requests. Name the placeholder after the diner. A real
    # registered account keeps the name its owner chose.
    if is_whatsapp_placeholder(user) and user.full_name != name:
        user.full_name = name
        db.flush()

    payload = ReservationCreate(
        restaurant_id=restaurant.id,
        party_size=party_size,
        reservation_date=target_date,
        reservation_start=time_str,
        source=source,
        special_requests=special_requests,
        zone=zone,
    )

    try:
        reservation = create_reservation(db, payload, user, source=source)
    except Exception as e:
        detail = getattr(e, "detail", str(e))
        return {"error": f"Could not book: {detail}"}

    return {
        "success": True,
        "reservation_id": reservation.id,
        "date": str(reservation.reservation_date),
        "time": reservation.reservation_start.strftime("%H:%M"),
        "party_size": reservation.party_size,
        "table": reservation.table.name if reservation.table else None,
        "special_requests": reservation.special_requests,
    }


def tool_cancel_reservation(
    db: Session,
    restaurant: Restaurant,
    user: User,
    reservation_id: str | None = None,
) -> dict:
    if reservation_id:
        reservation = db.get(Reservation, reservation_id)
    else:
        # Find most recent upcoming reservation for this user at this restaurant
        reservation = (
            db.query(Reservation)
            .filter(
                Reservation.restaurant_id == restaurant.id,
                Reservation.user_id == user.id,
                Reservation.status.in_(["pending", "confirmed"]),
                Reservation.reservation_date >= restaurant_today(restaurant),
            )
            .order_by(
                Reservation.reservation_date.asc(), Reservation.reservation_start.asc()
            )
            .first()
        )

    if not reservation:
        return {"error": "No upcoming reservation found to cancel."}

    # Scope to BOTH restaurant and the messaging customer. A crafted
    # reservation_id belonging to another guest at the same restaurant must not
    # be cancellable via the concierge.
    if reservation.restaurant_id != restaurant.id or reservation.user_id != user.id:
        return {"error": "Reservation does not belong to this customer."}

    if reservation.status in ("cancelled", "completed"):
        return {"error": f"Reservation is already {reservation.status}."}

    cancelled = cancel_reservation(db, reservation)
    return {
        "success": True,
        "reservation_id": cancelled.id,
        "date": str(cancelled.reservation_date),
        "time": cancelled.reservation_start.strftime("%H:%M"),
        "party_size": cancelled.party_size,
    }


def tool_modify_reservation(
    db: Session,
    restaurant: Restaurant,
    user: User,
    reservation_id: str | None = None,
    new_date: str | None = None,
    new_time: str | None = None,
    new_party_size: int | None = None,
    special_requests: str | None = None,
) -> dict:
    # Find the reservation to modify
    if reservation_id:
        old_res = db.get(Reservation, reservation_id)
    else:
        old_res = (
            db.query(Reservation)
            .filter(
                Reservation.restaurant_id == restaurant.id,
                Reservation.user_id == user.id,
                Reservation.status.in_(["pending", "confirmed"]),
                Reservation.reservation_date >= restaurant_today(restaurant),
            )
            .order_by(
                Reservation.reservation_date.asc(), Reservation.reservation_start.asc()
            )
            .first()
        )

    if not old_res:
        return {"error": "No upcoming reservation found to modify."}

    # Scope to BOTH restaurant and the messaging customer.
    if old_res.restaurant_id != restaurant.id or old_res.user_id != user.id:
        return {"error": "Reservation does not belong to this customer."}

    if new_date:
        try:
            parsed_date = date.fromisoformat(new_date)
        except ValueError:
            return {"error": f"Invalid date format: {new_date}. Use YYYY-MM-DD."}
    else:
        parsed_date = None

    # In place: same booking, same id. Cancel-then-create would leave a
    # cancelled duplicate in the panel, send a cancellation notice, and lose the
    # booking when the new slot was full.
    try:
        reservation = reschedule_reservation(
            db,
            old_res,
            new_date=parsed_date,
            new_start=new_time,
            new_party_size=new_party_size,
            special_requests=special_requests,
        )
    except Exception as e:
        detail = getattr(e, "detail", str(e))
        return {"error": f"Could not change the booking (it is unchanged): {detail}"}

    return {
        "success": True,
        "reservation_id": reservation.id,
        "date": str(reservation.reservation_date),
        "time": reservation.reservation_start.strftime("%H:%M"),
        "party_size": reservation.party_size,
        "table": reservation.table.name if reservation.table else None,
        "special_requests": reservation.special_requests,
    }


def tool_get_restaurant_info(restaurant: Restaurant, info_type: str) -> dict:
    if info_type == "address":
        return {
            "address": restaurant.address,
            "city": restaurant.city,
            "postal_code": restaurant.postal_code,
            "country": restaurant.country,
            "phone": restaurant.phone,
        }

    if info_type == "hours":
        hours_by_day: dict[int, list[dict]] = {}
        for h in restaurant.hours:
            if h.is_closed:
                hours_by_day.setdefault(h.day_of_week, []).append({"closed": True})
            else:
                hours_by_day.setdefault(h.day_of_week, []).append(
                    {
                        "opens": h.opens_at,
                        "closes": h.closes_at,
                    }
                )
        formatted = {}
        for day_idx in range(7):
            day_name = DAY_NAMES[day_idx]
            periods = hours_by_day.get(day_idx, [])
            if not periods or all(p.get("closed") for p in periods):
                formatted[day_name] = "Closed"
            else:
                formatted[day_name] = ", ".join(
                    f"{p['opens']}–{p['closes']}"
                    for p in periods
                    if not p.get("closed")
                )
        return {"hours": formatted}

    if info_type == "policies":
        return {
            "reservation_policy": restaurant.reservation_policy
            or "No specific policy.",
            "cancellation_policy": restaurant.cancellation_policy
            or "No specific cancellation policy.",
        }

    if info_type == "cuisine":
        return {
            "cuisine_type": restaurant.cuisine_type,
            "price_range": restaurant.price_range,
            "description": restaurant.description or "",
        }

    # general
    return {
        "name": restaurant.name,
        "cuisine_type": restaurant.cuisine_type,
        "address": restaurant.address,
        "city": restaurant.city,
        "phone": restaurant.phone,
        "website": restaurant.website,
        "price_range": restaurant.price_range,
        "description": restaurant.description or "",
    }


def tool_get_my_reservations(
    db: Session,
    restaurant: Restaurant,
    user: User,
) -> dict:
    reservations = (
        db.query(Reservation)
        .filter(
            Reservation.restaurant_id == restaurant.id,
            Reservation.user_id == user.id,
            Reservation.status.in_(["pending", "confirmed"]),
            Reservation.reservation_date >= restaurant_today(restaurant),
        )
        .order_by(
            Reservation.reservation_date.asc(), Reservation.reservation_start.asc()
        )
        .all()
    )

    if not reservations:
        return {"reservations": [], "message": "No upcoming reservations."}

    return {
        "reservations": [
            {
                "reservation_id": r.id,
                "date": str(r.reservation_date),
                "time": r.reservation_start.strftime("%H:%M"),
                "party_size": r.party_size,
                "status": r.status,
                "special_requests": r.special_requests,
            }
            for r in reservations
        ]
    }


def tool_escalate_to_staff(conversation_id: str, reason: str) -> dict:
    """Returns escalation info. Caller (concierge_service) handles the status update."""
    return {
        "escalated": True,
        "reason": reason,
        "message": "A staff member will respond shortly.",
    }
