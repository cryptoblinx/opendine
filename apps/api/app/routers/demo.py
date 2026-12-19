"""Live-demo endpoints: seed a demo takeaway restaurant and simulate orders.

Guarded behind DEMO_ENABLED=true: every route answers 404 otherwise.
"""

from __future__ import annotations

import random
import secrets
import string
from datetime import date

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.deps import DbSession
from app.models.daily_menu import DailyMenu, DailyMenuItem
from app.models.restaurant import Restaurant
from app.models.takeaway_order import TakeawayOrder, TakeawayOrderItem
from app.models.user import User
from app.schemas.user import Token, UserRead
from app.services.restaurant_service import make_unique_slug

router = APIRouter(prefix="/demo", tags=["demo"])

_DEMO_EMAIL = "demo-owner@example.com"
_DEMO_NAME = "Demo Takeaway"
_COOKIE_NAME = "access_token"
_COOKIE_MAX_AGE = settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60

# (name, description, price, portions)
_MENU: list[tuple[str, str, float, int]] = [
    ("Patatas bravas", "Fried potatoes with spicy tomato sauce", 4.50, 20),
    ("Croquettes", "Three per portion, house bechamel", 5.00, 15),
    ("Tomato bread", "With extra virgin olive oil", 2.50, 30),
    ("Fried squid", "With garlic mayonnaise", 7.50, 10),
    ("Lemonade", "Homemade, 33 cl", 2.50, 50),
]

_SEED_ORDERS = [
    ("Alex Example", [0, 2]),
    ("Sam Sample", [1, 3]),
    ("Jamie Test", [4, 0]),
]

_DEMO_CUSTOMER_NAMES = [
    "Robin Demo",
    "Casey Sample",
    "Taylor Example",
    "Jordan Test",
    "Morgan Placeholder",
    "Riley Fictional",
]


def _order_number() -> str:
    return "".join(random.choices(string.digits, k=4))


def _guard() -> None:
    if not settings.DEMO_ENABLED:
        raise HTTPException(status_code=404, detail="Not found")


def _demo_owner(db: Session) -> User | None:
    return db.query(User).filter(User.email == _DEMO_EMAIL).first()


def _demo_restaurant(db: Session, owner: User) -> Restaurant | None:
    return (
        db.query(Restaurant)
        .filter(
            Restaurant.owner_id == owner.id,
            Restaurant.restaurant_type == "takeaway",
        )
        .first()
    )


def _todays_menu(db: Session, restaurant: Restaurant) -> DailyMenu | None:
    return (
        db.query(DailyMenu)
        .filter(
            DailyMenu.restaurant_id == restaurant.id,
            DailyMenu.menu_date == date.today(),
        )
        .first()
    )


def _add_order(
    db: Session,
    restaurant: Restaurant,
    menu: DailyMenu,
    customer_name: str,
    items: list[DailyMenuItem],
    status: str,
) -> TakeawayOrder:
    order = TakeawayOrder(
        menu_id=menu.id,
        restaurant_id=restaurant.id,
        order_number=_order_number(),
        customer_name=customer_name,
        total_price=round(sum(float(it.price) for it in items), 2),
        status=status,
        payment_status="paid",
    )
    db.add(order)
    db.flush()
    for item in items:
        db.add(
            TakeawayOrderItem(
                order_id=order.id,
                menu_item_id=item.id,
                name=item.name,
                quantity=1,
                unit_price=item.price,
            )
        )
    return order


def _ensure_demo(db: Session) -> User:
    """Find or create the demo owner, restaurant, today's menu and past orders.

    Idempotent. The owner's password is random and never shown: the demo signs
    in through the cookie these endpoints set.
    """
    user = _demo_owner(db)
    if not user:
        user = User(
            email=_DEMO_EMAIL,
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            full_name="Demo Owner",
            role="restaurant_admin",
            is_active=True,
        )
        db.add(user)
        db.flush()

    restaurant = _demo_restaurant(db, user)
    if not restaurant:
        restaurant = Restaurant(
            owner_id=user.id,
            slug=make_unique_slug(db, _DEMO_NAME),
            name=_DEMO_NAME,
            cuisine_type="tapas",
            price_range=1,
            address="1 Example Street",
            city="Springfield",
            postal_code="00001",
            approval_status="approved",
            restaurant_type="takeaway",
        )
        db.add(restaurant)
        db.flush()

    menu = _todays_menu(db, restaurant)
    if not menu:
        menu = DailyMenu(
            restaurant_id=restaurant.id, menu_date=date.today(), is_active=True
        )
        db.add(menu)
        db.flush()
        for sort_order, (name, description, price, portions) in enumerate(_MENU):
            db.add(
                DailyMenuItem(
                    menu_id=menu.id,
                    name=name,
                    description=description,
                    price=price,
                    portions_total=portions,
                    portions_remaining=portions,
                    sort_order=sort_order,
                )
            )
        db.flush()

    has_orders = (
        db.query(TakeawayOrder)
        .filter(
            TakeawayOrder.restaurant_id == restaurant.id,
            TakeawayOrder.status == "picked_up",
        )
        .count()
    )
    if not has_orders:
        items = db.query(DailyMenuItem).filter(DailyMenuItem.menu_id == menu.id).all()
        for customer_name, indices in _SEED_ORDERS:
            _add_order(
                db,
                restaurant,
                menu,
                customer_name,
                [items[i] for i in indices],
                "picked_up",
            )

    db.commit()
    db.refresh(user)
    return user


def _set_cookie(response: Response, user: User) -> str:
    token = create_access_token(user.id, token_version=user.token_version)
    response.set_cookie(
        key=_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=True,
        samesite="none",
        max_age=_COOKIE_MAX_AGE,
        path="/",
    )
    return token


@router.post("/seed", response_model=Token)
def demo_seed(response: Response, db: DbSession):
    """Find or create the demo data and sign the caller in as its owner."""
    _guard()
    user = _ensure_demo(db)
    token = _set_cookie(response, user)
    return Token(access_token=token, user=UserRead.model_validate(user))


@router.post("/simulate-order")
def demo_simulate_order(db: DbSession):
    """Create a random pending order for the demo restaurant. No auth needed."""
    _guard()

    user = _demo_owner(db)
    if not user:
        raise HTTPException(status_code=404, detail="Run /demo/seed first")
    restaurant = _demo_restaurant(db, user)
    if not restaurant:
        raise HTTPException(status_code=404, detail="Demo restaurant not found")
    menu = _todays_menu(db, restaurant)
    if not menu:
        raise HTTPException(status_code=404, detail="No menu for today: run /demo/seed")

    items = db.query(DailyMenuItem).filter(DailyMenuItem.menu_id == menu.id).all()
    if len(items) < 2:
        raise HTTPException(status_code=422, detail="Not enough menu items")

    order = _add_order(
        db,
        restaurant,
        menu,
        random.choice(_DEMO_CUSTOMER_NAMES),
        random.sample(items, 2),
        "pending",
    )
    db.commit()
    db.refresh(order)
    return {"order_number": order.order_number, "customer_name": order.customer_name}


@router.get("/start")
def demo_start(db: DbSession):
    """Full-navigation entry point for mobile browsers.

    Safari ITP blocks cookies set via XHR from a different origin. Navigating
    the browser straight to this endpoint sets the cookie during a top-level
    request, which Safari treats as first-party, then redirects to the
    dashboard.
    """
    _guard()
    user = _ensure_demo(db)
    response = RedirectResponse(
        url=f"{settings.PUBLIC_URL.rstrip('/')}/takeaway/dashboard", status_code=302
    )
    _set_cookie(response, user)
    return response
