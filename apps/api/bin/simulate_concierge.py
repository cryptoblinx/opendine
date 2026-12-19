"""
Full concierge simulation — no Twilio needed.
Calls process_inbound_message() directly with a seeded test restaurant.

Usage (local, reads apps/api/.env):
    cd apps/api && uv run python bin/simulate_concierge.py
"""

import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Load .env before app imports so values override any empty system env vars
_env_file = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.exists(_env_file):
    with open(_env_file) as _f:
        for _line in _f:
            _line = _line.strip()
            if _line and not _line.startswith("#") and "=" in _line:
                _k, _, _v = _line.partition("=")
                os.environ[_k.strip()] = _v.strip()

from app.core.database import SessionLocal
from app.models.restaurant import Restaurant, RestaurantHours
from app.models.user import User
from app.models.whatsapp import WhatsAppNumber
from app.core.security import hash_password
from app.services.concierge_service import process_inbound_message

CUSTOMER_PHONE = "+34600000001"
RESTAURANT_PHONE = "+34600000002"  # fake number the simulation routes to

MESSAGES = [
    "Hi there! I'd like to book a table for Saturday night",
    "There are 3 of us, around 9pm",
    "Yes, perfect, I confirm",
    "What time do you open on Sundays?",
    "Thanks, see you on Saturday!",
]


def seed_restaurant(db) -> Restaurant:
    """Create or reuse the simulation restaurant."""
    existing = db.query(Restaurant).filter(Restaurant.slug == "sim-demo-bistro").first()
    if existing:
        print(f"  Using existing restaurant: {existing.name} ({existing.id})")
        return existing

    owner = User(
        email="sim-owner@example.com",
        hashed_password=hash_password("Test1234!"),
        full_name="Simulated Owner",
        role="restaurant_admin",
    )
    db.add(owner)
    db.flush()

    restaurant = Restaurant(
        name="Demo Bistro",
        slug="sim-demo-bistro",
        cuisine_type="spanish",
        price_range=2,
        address="1 Example Street",
        city="Exampletown",
        postal_code="00000",
        country="ES",
        phone="+34600000001",
        reservation_policy="Reservations are confirmed at least 2 hours in advance.",
        cancellation_policy="Free cancellation up to 24 hours before.",
        deposit_required=False,
        deposit_amount_cents=0,
        approval_status="approved",
        is_active=True,
        whatsapp_enabled=True,
        whatsapp_claude_branding=True,
        owner_id=owner.id,
    )
    db.add(restaurant)
    db.flush()

    # Opening hours: Tue-Sun 13:00-16:00 and 20:00-23:30
    for day in range(7):
        closed = day == 0  # Monday closed
        if closed:
            db.add(
                RestaurantHours(
                    restaurant_id=restaurant.id, day_of_week=day, is_closed=True
                )
            )
        else:
            db.add(
                RestaurantHours(
                    restaurant_id=restaurant.id,
                    day_of_week=day,
                    opens_at="13:00",
                    closes_at="16:00",
                    is_closed=False,
                )
            )
            db.add(
                RestaurantHours(
                    restaurant_id=restaurant.id,
                    day_of_week=day,
                    opens_at="20:00",
                    closes_at="23:30",
                    is_closed=False,
                )
            )

    # Seed WhatsApp number
    wa = (
        db.query(WhatsAppNumber)
        .filter(WhatsAppNumber.phone_number == RESTAURANT_PHONE)
        .first()
    )
    if not wa:
        db.add(
            WhatsAppNumber(
                restaurant_id=restaurant.id,
                phone_number=RESTAURANT_PHONE,
                is_active=True,
            )
        )

    db.commit()
    db.refresh(restaurant)
    print(f"  Created restaurant: {restaurant.name} ({restaurant.id})")
    return restaurant


def run():
    db = SessionLocal()
    try:
        print("\n🍽️  Concierge Simulation")
        print("=" * 50)

        restaurant = seed_restaurant(db)

        # Reset any prior sim conversation so we start clean
        from app.models.whatsapp import WhatsAppConversation, WhatsAppMessage

        old_convs = (
            db.query(WhatsAppConversation)
            .filter(
                WhatsAppConversation.restaurant_id == restaurant.id,
                WhatsAppConversation.customer_phone == CUSTOMER_PHONE,
            )
            .all()
        )
        for c in old_convs:
            db.query(WhatsAppMessage).filter(
                WhatsAppMessage.conversation_id == c.id
            ).delete()
            db.delete(c)
        db.commit()

        print(f"\n📱 Customer: {CUSTOMER_PHONE}")
        print(f"🏠 Restaurant: {restaurant.name}")
        print("=" * 50)

        # Patch _send in concierge_service (it imports _send directly, not via module ref)
        import app.services.concierge_service as cc_svc

        replies = []

        def fake_send(to, body, **_kwargs):
            replies.append(body)
            print(f"\n🤖 Concierge → {to}:\n{body}\n{'─' * 40}")

        cc_svc._send = fake_send

        for msg in MESSAGES:
            print(f"\n👤 Customer: {msg}")
            replies.clear()
            process_inbound_message(
                db=db,
                restaurant=restaurant,
                customer_phone=CUSTOMER_PHONE,
                message_body=msg,
                twilio_sid=None,
            )
            if not replies:
                print("  (no reply sent)")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback

        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    run()
