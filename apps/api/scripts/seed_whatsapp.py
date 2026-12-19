"""
Point a WhatsApp number at a restaurant and enable WhatsApp on it.

Run after setting the Twilio env vars (TWILIO_WHATSAPP_FROM):
    python -m scripts.seed_whatsapp

The restaurant is SEED_WHATSAPP_RESTAURANT_SLUG, or the demo restaurant
created by `python -m scripts.seed`.
"""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber

DEFAULT_SLUG = "demo-bistro"


def assign_whatsapp_number(db, restaurant, phone_number: str) -> str:
    """Point `phone_number` at `restaurant`, and return what changed.

    Does not commit — the caller owns the transaction, so a failure here
    rolls back the restaurant flags set alongside it rather than leaving
    a half-applied seed.
    """
    # whatsapp_numbers is strictly 1:1 in BOTH directions — there is a
    # unique constraint on phone_number AND one on restaurant_id — so
    # reconciling needs both lookups. Consulting only one leaves the other
    # constraint to be discovered as an IntegrityError at commit.
    by_number = (
        db.query(WhatsAppNumber)
        .filter(WhatsAppNumber.phone_number == phone_number)
        .first()
    )
    by_restaurant = (
        db.query(WhatsAppNumber)
        .filter(WhatsAppNumber.restaurant_id == restaurant.id)
        .first()
    )

    def _release(row) -> str:
        """Detach a number from its current restaurant and say whose it was.

        The previous owner also loses whatsapp_enabled: it has just become
        unreachable, and a restaurant showing "WhatsApp active" while every
        message routes elsewhere is worse than one showing it off.
        """
        owner = db.get(Restaurant, row.restaurant_id)
        name = owner.name if owner else row.restaurant_id
        if owner is not None and owner.id != restaurant.id:
            owner.whatsapp_enabled = False
        return name

    if (
        by_number is not None
        and by_restaurant is not None
        and by_number is not by_restaurant
    ):
        # Both constraints occupied by DIFFERENT rows: another restaurant
        # holds this number, and this restaurant already holds another. They must
        # collapse to one row, so the other restaurant's is deleted to free
        # the number before this restaurant's row is repointed at it. The flush
        # is required — without it both rows carry the same phone_number
        # inside the transaction and uq_..._phone fires on commit.
        freed_from = _release(by_number)
        old_number = by_restaurant.phone_number
        db.delete(by_number)
        db.flush()
        by_restaurant.phone_number = phone_number
        by_restaurant.is_active = True
        action = (
            f"moved {restaurant.name} from {old_number}; "
            f"taken from {freed_from} (WhatsApp disabled there)"
        )
    elif by_number is not None:
        if by_number.restaurant_id == restaurant.id:
            by_number.is_active = True
            action = f"already pointed at {restaurant.name}; reactivated"
        else:
            freed_from = _release(by_number)
            by_number.restaurant_id = restaurant.id
            by_number.is_active = True
            action = (
                f"REASSIGNED from {freed_from} to {restaurant.name} "
                f"(WhatsApp disabled on {freed_from}, now unreachable)"
            )
    elif by_restaurant is not None:
        # The restaurant has a row on a different number — the ordinary case
        # when TWILIO_WHATSAPP_FROM changes, e.g. moving off the shared
        # sandbox number onto a provisioned sender. Repoint it rather than
        # inserting a second row, which uq_..._restaurant forbids.
        old_number = by_restaurant.phone_number
        by_restaurant.phone_number = phone_number
        by_restaurant.is_active = True
        action = f"{restaurant.name} moved from {old_number} to this number"
    else:
        db.add(
            WhatsAppNumber(
                restaurant_id=restaurant.id,
                phone_number=phone_number,
                is_active=True,
            )
        )
        action = f"created, pointing at {restaurant.name}"

    return action


def seed_whatsapp():
    db = SessionLocal()
    try:
        slug = os.environ.get("SEED_WHATSAPP_RESTAURANT_SLUG", DEFAULT_SLUG)
        restaurant = (
            db.query(Restaurant)
            .filter(
                Restaurant.slug == slug,
            )
            .first()
        )

        if not restaurant:
            print(f"ERROR: Restaurant '{slug}' not found. Run scripts.seed first.")
            sys.exit(1)

        print(f"Restaurant: {restaurant.name} ({restaurant.id})")

        twilio_from = (
            settings.TWILIO_WHATSAPP_FROM.replace("whatsapp:", "") or "+14155238886"
        )

        # Enable WhatsApp on the restaurant
        restaurant.whatsapp_enabled = True
        restaurant.whatsapp_claude_branding = True
        restaurant.whatsapp_greeting = (
            f"Hi! I am the virtual assistant of {restaurant.name}. "
            "I can make, change or cancel a reservation for you. How can I help?"
        )

        action = assign_whatsapp_number(db, restaurant, twilio_from)

        # Committed BEFORE reporting: printing success lines first and
        # committing at the end would describe a database state that a
        # constraint failure then rolls back in its entirety.
        db.commit()

        print("  OK WhatsApp enabled on restaurant")
        print(f"  OK {twilio_from}: {action}")
        print("\nDone!")
        print("\nTwilio sandbox webhook URL:")
        print(f"  {settings.API_URL}/webhooks/whatsapp")
        print("\nTest: Send 'join <sandbox-keyword>' to +1 415 523 8886 on WhatsApp,")
        print(f"then message that number to reach {restaurant.name}.")

    finally:
        db.close()


if __name__ == "__main__":
    seed_whatsapp()
