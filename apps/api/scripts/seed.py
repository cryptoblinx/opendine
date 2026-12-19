"""
Seed obviously fake demo data: one admin, one owner, three diners, a
reservations restaurant ("Demo Bistro") with hours, tables, bookings, a
waitlist entry and reviews, and a takeaway restaurant with today's menu.

Run:  python -m scripts.seed            (add --if-empty to skip when already seeded)

Passwords come from SEED_ADMIN_PASSWORD, SEED_OWNER_PASSWORD and
SEED_DINER_PASSWORD. Any that is unset is generated at random and printed
once at the end. Safe to run more than once: existing rows are updated.
"""

import os
import secrets
import sys
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.timezone import default_today  # noqa: E402
from app.models.daily_menu import DailyMenu, DailyMenuItem  # noqa: E402
from app.models.reservation import Reservation  # noqa: E402
from app.models.restaurant import Restaurant, RestaurantHours  # noqa: E402
from app.models.review import Review  # noqa: E402
from app.models.table import Table  # noqa: E402
from app.models.user import User  # noqa: E402
from app.models.waitlist import WaitlistEntry  # noqa: E402

SEED_MARKER = "demo_seed:"

ADMIN_EMAIL = "admin@example.com"
OWNER_EMAIL = "owner@example.com"
DINERS = [
    ("diner1@example.com", "Alex Example", "+34600000001"),
    ("diner2@example.com", "Sam Sample", "+34600000002"),
    ("diner3@example.com", "Jamie Test", "+34600000003"),
]

BISTRO = {
    "slug": "demo-bistro",
    "name": "Demo Bistro",
    "description": "A fictional restaurant for trying the platform.",
    "cuisine_type": "mediterranean",
    "price_range": 2,
    "address": "1 Example Street",
    "city": "Springfield",
    "postal_code": "00001",
    "neighborhood": "Old Town",
    "phone": "+34600000010",
    "email": "bistro@example.com",
    "website": "https://example.com",
    "reservation_policy": "Tables are held for 15 minutes.",
    "cancellation_policy": "Please cancel at least 2 hours ahead.",
    "restaurant_type": "reservations",
}

TAKEAWAY = {
    "slug": "demo-takeaway-kitchen",
    "name": "Demo Takeaway Kitchen",
    "description": "A fictional takeaway counter with a daily menu.",
    "cuisine_type": "tapas",
    "price_range": 1,
    "address": "2 Example Street",
    "city": "Springfield",
    "postal_code": "00001",
    "phone": "+34600000020",
    "restaurant_type": "takeaway",
}

# Lunch 13:00-16:00 and dinner 20:00-23:00, closed on Mondays (0).
HOURS = [
    {"day_of_week": day, "opens_at": opens, "closes_at": closes, "is_closed": False}
    for day in range(1, 7)
    for opens, closes in (("13:00", "16:00"), ("20:00", "23:00"))
] + [{"day_of_week": 0, "opens_at": None, "closes_at": None, "is_closed": True}]

TABLES = [
    {"name": "T1", "min_capacity": 1, "max_capacity": 2, "zone": "indoor"},
    {"name": "T2", "min_capacity": 1, "max_capacity": 2, "zone": "indoor"},
    {"name": "T3", "min_capacity": 2, "max_capacity": 4, "zone": "indoor"},
    {"name": "T4", "min_capacity": 2, "max_capacity": 4, "zone": "terrace"},
    {"name": "T5", "min_capacity": 4, "max_capacity": 6, "zone": "terrace"},
    {"name": "T6", "min_capacity": 6, "max_capacity": 10, "zone": "private"},
]

# (key, diner index, table, days from today, party, start, status)
RESERVATIONS = [
    ("past-1", 0, "T3", -3, 4, "21:00", "completed"),
    ("past-2", 1, "T1", -2, 2, "14:00", "no_show"),
    ("today-1", 0, "T4", 0, 3, "21:00", "confirmed"),
    ("today-2", 2, "T2", 0, 2, "14:30", "confirmed"),
    ("next-1", 1, "T5", 2, 5, "20:30", "confirmed"),
    ("next-2", 2, "T6", 5, 8, "21:30", "confirmed"),
]

MENU = [
    ("Soup of the day", "Ask what is cooking", 5.00, 20),
    ("Vegetable rice", "Seasonal vegetables", 9.50, 15),
    ("Grilled chicken", "With roast potatoes", 11.00, 12),
    ("Fruit salad", "Fresh fruit", 4.00, 25),
]


def _password(env_name: str, generated: dict[str, str]) -> str:
    value = os.environ.get(env_name)
    if value:
        return value
    value = secrets.token_urlsafe(12)
    generated[env_name] = value
    return value


def _user(db, email, full_name, role, password, phone=None) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(email=email)
        db.add(user)
    user.full_name = full_name
    user.role = role
    user.phone = phone
    user.is_active = True
    user.preferred_language = "en"
    user.hashed_password = hash_password(password)
    db.flush()
    return user


def _restaurant(db, owner: User, data: dict) -> Restaurant:
    restaurant = db.query(Restaurant).filter(Restaurant.slug == data["slug"]).first()
    if not restaurant:
        restaurant = Restaurant(owner_id=owner.id, slug=data["slug"])
        db.add(restaurant)
    for field, value in data.items():
        setattr(restaurant, field, value)
    restaurant.owner_id = owner.id
    restaurant.approval_status = "approved"
    restaurant.is_active = True
    db.flush()
    return restaurant


def _hours(db, restaurant: Restaurant) -> None:
    db.query(RestaurantHours).filter(
        RestaurantHours.restaurant_id == restaurant.id
    ).delete()
    for row in HOURS:
        db.add(RestaurantHours(restaurant_id=restaurant.id, **row))
    db.flush()


def _tables(db, restaurant: Restaurant) -> dict[str, Table]:
    tables = {}
    for data in TABLES:
        table = (
            db.query(Table)
            .filter(Table.restaurant_id == restaurant.id, Table.name == data["name"])
            .first()
        )
        if not table:
            table = Table(restaurant_id=restaurant.id, name=data["name"])
            db.add(table)
        table.min_capacity = data["min_capacity"]
        table.max_capacity = data["max_capacity"]
        table.zone = data["zone"]
        table.is_active = True
        tables[data["name"]] = table
    db.flush()
    return tables


def _duration(restaurant: Restaurant, party: int) -> int:
    if party <= 2:
        return restaurant.duration_1_2
    if party <= 4:
        return restaurant.duration_3_4
    return restaurant.duration_5_plus


def _reservations(db, restaurant, tables, diners) -> None:
    today = default_today()
    for key, diner, table, offset, party, start, status in RESERVATIONS:
        marker = f"{SEED_MARKER}{key}"
        start_dt = datetime.combine(
            date(2000, 1, 1), datetime.strptime(start, "%H:%M").time()
        )
        end_dt = start_dt + timedelta(minutes=_duration(restaurant, party))
        row = (
            db.query(Reservation)
            .filter(
                Reservation.restaurant_id == restaurant.id,
                Reservation.special_requests == marker,
            )
            .first()
        )
        if not row:
            row = Reservation(restaurant_id=restaurant.id, special_requests=marker)
            db.add(row)
        row.user_id = diners[diner].id
        row.table_id = tables[table].id
        row.party_size = party
        row.reservation_date = today + timedelta(days=offset)
        row.reservation_start = start_dt.time()
        row.reservation_end = end_dt.time()
        row.status = status
        row.source = "app"
    db.flush()


def _waitlist(db, restaurant, diner) -> None:
    target = default_today() + timedelta(days=1)
    exists = (
        db.query(WaitlistEntry)
        .filter(
            WaitlistEntry.restaurant_id == restaurant.id,
            WaitlistEntry.user_id == diner.id,
            WaitlistEntry.requested_date == target,
        )
        .first()
    )
    if not exists:
        db.add(
            WaitlistEntry(
                restaurant_id=restaurant.id,
                user_id=diner.id,
                requested_date=target,
                requested_time="21:00",
                party_size=2,
                status="waiting",
            )
        )
    db.flush()


def _reviews(db, restaurant, diners) -> None:
    for diner, rating, comment in (
        (diners[0], 5, "Lovely evening, friendly staff."),
        (diners[1], 4, "Good food, a little noisy."),
    ):
        review = (
            db.query(Review)
            .filter(Review.restaurant_id == restaurant.id, Review.user_id == diner.id)
            .first()
        )
        if not review:
            review = Review(restaurant_id=restaurant.id, user_id=diner.id)
            db.add(review)
        review.rating = rating
        review.comment = comment
        review.is_visible = True
    db.flush()


def _menu(db, restaurant) -> None:
    today = default_today()
    menu = (
        db.query(DailyMenu)
        .filter(DailyMenu.restaurant_id == restaurant.id, DailyMenu.menu_date == today)
        .first()
    )
    if menu:
        return
    menu = DailyMenu(restaurant_id=restaurant.id, menu_date=today, is_active=True)
    db.add(menu)
    db.flush()
    for order, (name, description, price, portions) in enumerate(MENU):
        db.add(
            DailyMenuItem(
                menu_id=menu.id,
                name=name,
                description=description,
                price=price,
                portions_total=portions,
                portions_remaining=portions,
                sort_order=order,
            )
        )
    db.flush()


def seed() -> dict[str, str]:
    """Write the demo data; return the passwords that were generated."""
    generated: dict[str, str] = {}
    db = SessionLocal()
    try:
        _user(
            db, ADMIN_EMAIL, "Demo Admin", "platform_admin",
            _password("SEED_ADMIN_PASSWORD", generated),
        )  # fmt: skip
        owner = _user(
            db, OWNER_EMAIL, "Demo Owner", "restaurant_admin",
            _password("SEED_OWNER_PASSWORD", generated), "+34600000009",
        )  # fmt: skip
        diner_password = _password("SEED_DINER_PASSWORD", generated)
        diners = [
            _user(db, email, name, "diner", diner_password, phone)
            for email, name, phone in DINERS
        ]

        bistro = _restaurant(db, owner, BISTRO)
        _hours(db, bistro)
        tables = _tables(db, bistro)
        _reservations(db, bistro, tables, diners)
        _waitlist(db, bistro, diners[2])
        _reviews(db, bistro, diners)

        takeaway = _restaurant(db, owner, TAKEAWAY)
        _hours(db, takeaway)
        _menu(db, takeaway)

        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
    return generated


def _already_seeded() -> bool:
    db = SessionLocal()
    try:
        return db.query(User).filter(User.email == ADMIN_EMAIL).first() is not None
    finally:
        db.close()


def main() -> None:
    if "--if-empty" in sys.argv[1:] and _already_seeded():
        print("Demo data already present, skipping the seed.")
        return
    generated = seed()
    print("Seeded demo data (all names, emails and phones are fictional).")
    print(f"  Admin:  {ADMIN_EMAIL}")
    print(f"  Owner:  {OWNER_EMAIL}")
    print(f"  Diners: {', '.join(email for email, _, _ in DINERS)}")
    if generated:
        print("Generated passwords (set SEED_*_PASSWORD to choose your own):")
        for name, value in generated.items():
            print(f"  {name} = {value}")
    print(f"Done at {datetime.now(timezone.utc).isoformat(timespec='seconds')}.")


if __name__ == "__main__":
    main()
