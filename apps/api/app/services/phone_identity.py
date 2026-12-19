"""Which phone numbers the platform has actually proven.

A phone typed into a profile proves nothing. A number is proven when its owner
confirmed it with a code (`phone_verified_at`) or when it belongs to a concierge
placeholder account, which only ever exists because that number wrote to us.

Imports models only, never other services, so any service can import it.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.guest_profile import GuestProfile
from app.models.notification import Notification
from app.models.reservation import Reservation
from app.models.review import Review
from app.models.user import User
from app.models.waitlist import WaitlistEntry
from app.models.whatsapp import WhatsAppConversation

# Marks the placeholder account created for a diner first seen on WhatsApp
# (concierge_service.find_or_create_user). It is also an unusable password.
WHATSAPP_PLACEHOLDER_PASSWORD = "!whatsapp_ghost"


def phone_is_proven(user: User) -> bool:
    return (
        user.phone_verified_at is not None
        or user.hashed_password == WHATSAPP_PLACEHOLDER_PASSWORD
    )


def verified_owner(db: Session, phone: str) -> User | None:
    """The account that proved this number, the most recently verified first."""
    return (
        db.query(User)
        .filter(User.phone == phone, User.phone_verified_at.is_not(None))
        .order_by(User.phone_verified_at.desc(), User.id)
        .first()
    )


# Rows that follow a diner's number from its concierge placeholder to the
# account that proved it. Everything else with a users.id FK stays where it is:
# audit_log (an audit trail is never rewritten), group, restaurant,
# restaurant_staff, staff_ops and support_ticket belong to owners, staff
# and admins, which a placeholder never is.
_MOVED_WITH_THE_NUMBER = (
    (Reservation, Reservation.user_id),
    (WhatsAppConversation, WhatsAppConversation.user_id),
    (WaitlistEntry, WaitlistEntry.user_id),
    (Review, Review.user_id),
    (Notification, Notification.user_id),
)


def confirm_phone(db: Session, user: User, phone: str) -> None:
    """Mark `phone` proven for `user` and make them its only verified owner.

    `phone` is the number the code was checked against. The caller has locked
    `user`'s row and seen it still holds that number; the number is passed in
    so nothing here reads a value another request may have changed since.
    Another account's verification of the number is cleared, and the history
    it built up as a placeholder moves to `user`. The caller commits.
    """
    user.phone_verified_at = datetime.now(timezone.utc)
    others = (
        db.query(User)
        .filter(
            User.phone == phone,
            User.id != user.id,
            User.phone_verified_at.is_not(None),
        )
        .all()
    )
    for other in others:
        other.phone_verified_at = None
    move_placeholder_history(db, user, phone)
    db.flush()


def move_placeholder_history(db: Session, account: User, phone: str) -> None:
    """Give `account` what the placeholder(s) for `phone` accumulated.

    The placeholder stays: it is the concierge's record of who wrote first.
    """
    placeholders = (
        db.query(User.id)
        .filter(
            User.phone == phone,
            User.id != account.id,
            User.hashed_password == WHATSAPP_PLACEHOLDER_PASSWORD,
        )
        .all()
    )
    ghost_ids = [row.id for row in placeholders]
    if not ghost_ids:
        return
    for model, column in _MOVED_WITH_THE_NUMBER:
        db.query(model).filter(column.in_(ghost_ids)).update(
            {column.key: account.id}, synchronize_session="fetch"
        )
    _move_guest_profiles(db, account, ghost_ids)


def _move_guest_profiles(db: Session, account: User, ghost_ids: list[str]) -> None:
    """One profile per restaurant and diner: the account's own wins."""
    held = {
        row.restaurant_id
        for row in db.query(GuestProfile.restaurant_id).filter(
            GuestProfile.user_id == account.id
        )
    }
    ghost_profiles = (
        db.query(GuestProfile)
        .filter(GuestProfile.user_id.in_(ghost_ids))
        .order_by(GuestProfile.created_at, GuestProfile.id)
        .all()
    )
    for profile in ghost_profiles:
        if profile.restaurant_id in held:
            continue
        profile.user_id = account.id
        held.add(profile.restaurant_id)
