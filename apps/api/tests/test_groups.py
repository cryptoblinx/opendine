"""Integration tests for restaurant groups."""

from datetime import date
from unittest.mock import MagicMock, patch

from app.models.group import RestaurantGroup
from app.services.concierge_service import build_system_prompt
from app.services.group_service import (
    get_group_alternatives,
    get_group_siblings_context,
)
from app.models.restaurant import Restaurant


def test_restaurant_group_model_exists():
    """RestaurantGroup model is importable and has expected columns."""
    assert hasattr(RestaurantGroup, "id")
    assert hasattr(RestaurantGroup, "name")
    assert hasattr(RestaurantGroup, "slug")
    assert hasattr(RestaurantGroup, "owner_id")
    assert hasattr(RestaurantGroup, "is_active")


def test_restaurant_has_group_id():
    """Restaurant model has group_id column."""
    assert hasattr(Restaurant, "group_id")


def make_mock_restaurant(rid, name, slug, address, cover=None, group_id="g1"):
    r = MagicMock()
    r.id = rid
    r.name = name
    r.slug = slug
    r.address = address
    r.city = "Valencia"
    r.cover_image_url = cover
    r.group_id = group_id
    r.is_active = True
    r.approval_status = "approved"
    return r


def test_get_group_alternatives_returns_siblings_with_slots():
    """get_group_alternatives returns alternatives for siblings that have slots."""
    db = MagicMock()
    source = make_mock_restaurant("r1", "Demo Bistro", "demo-bistro", "Calle 1")
    sibling = make_mock_restaurant("r2", "Test Market", "mercado-central", "Calle 2")
    db.query.return_value.filter.return_value.all.return_value = [sibling]

    with patch("app.services.group_service.compute_availability") as mock_avail:
        mock_avail.return_value = MagicMock(
            slots=[
                MagicMock(time="21:00", available=True),
                MagicMock(time="21:30", available=True),
                MagicMock(time="22:00", available=False),
            ]
        )
        result = get_group_alternatives(
            db=db,
            source_restaurant=source,
            group_id="g1",
            req_date=date(2026, 6, 10),
            party_size=2,
        )

    assert len(result) == 1
    alt = result[0]
    assert alt.restaurant_id == "r2"
    assert alt.restaurant_name == "Test Market"
    assert alt.available_slots == ["21:00", "21:30"]
    assert alt.next_available == "21:00"


def test_get_group_alternatives_excludes_sibling_with_no_slots():
    """Siblings with zero available slots are excluded."""
    db = MagicMock()
    source = make_mock_restaurant("r1", "Demo Bistro", "demo-bistro", "Calle 1")
    sibling = make_mock_restaurant("r2", "Closed Place", "closed-place", "Calle 3")
    db.query.return_value.filter.return_value.all.return_value = [sibling]

    with patch("app.services.group_service.compute_availability") as mock_avail:
        mock_avail.return_value = MagicMock(
            slots=[MagicMock(time="21:00", available=False)]
        )
        result = get_group_alternatives(
            db=db,
            source_restaurant=source,
            group_id="g1",
            req_date=date(2026, 6, 10),
            party_size=2,
        )

    assert result == []


def test_get_group_alternatives_swallows_availability_errors():
    """Errors computing a sibling's availability are logged and skipped."""
    db = MagicMock()
    source = make_mock_restaurant("r1", "Demo Bistro", "demo-bistro", "Calle 1")
    sibling = make_mock_restaurant("r2", "Broken", "broken", "Calle 4")
    db.query.return_value.filter.return_value.all.return_value = [sibling]

    with patch(
        "app.services.group_service.compute_availability",
        side_effect=Exception("DB error"),
    ):
        result = get_group_alternatives(
            db=db,
            source_restaurant=source,
            group_id="g1",
            req_date=date(2026, 6, 10),
            party_size=2,
        )

    assert result == []


def test_get_group_siblings_context_returns_empty_when_no_group():
    """Returns [] when restaurant has no group."""
    db = MagicMock()
    restaurant = MagicMock()
    restaurant.group_id = None
    restaurant.id = "r1"

    result = get_group_siblings_context(db, restaurant)
    assert result == []
    db.query.assert_not_called()


def test_get_group_siblings_context_returns_siblings():
    """Returns sibling info dicts when group exists."""
    db = MagicMock()
    restaurant = MagicMock()
    restaurant.group_id = "g1"
    restaurant.id = "r1"

    sibling = MagicMock()
    sibling.name = "Test Market"
    sibling.address = "Calle Falsa 12"
    sibling.city = "Valencia"
    sibling.slug = "mercado-central"
    db.query.return_value.filter.return_value.all.return_value = [sibling]

    result = get_group_siblings_context(db, restaurant)
    assert len(result) == 1
    assert result[0]["name"] == "Test Market"
    assert result[0]["slug"] == "mercado-central"
    assert "Valencia" in result[0]["address"]


def test_build_system_prompt_includes_siblings_when_group():
    """build_system_prompt includes sibling context when restaurant has a group."""
    restaurant = MagicMock()
    restaurant.name = "Demo Bistro"
    restaurant.city = "Valencia"
    restaurant.address = "Calle Mayor 5"
    restaurant.postal_code = "46001"
    restaurant.phone = "+34 600 000 000"
    restaurant.cuisine_type = "tapas"
    restaurant.price_range = 2
    restaurant.website = None
    restaurant.reservation_policy = None
    restaurant.cancellation_policy = None
    restaurant.deposit_required = False
    restaurant.deposit_amount_cents = 0
    restaurant.whatsapp_claude_branding = False
    restaurant.whatsapp_greeting = None
    restaurant.group_id = "g1"
    restaurant.hours = []

    db = MagicMock()
    siblings = [
        {
            "name": "Test Market",
            "address": "Calle Falsa 12, Valencia",
            "slug": "mercado-central",
        }
    ]

    with patch(
        "app.services.concierge_service.get_group_siblings_context",
        return_value=siblings,
    ):
        prompt = build_system_prompt(restaurant, db)

    assert "Test Market" in prompt
    assert "mercado-central" in prompt


def test_build_system_prompt_no_siblings_when_no_group():
    """build_system_prompt does not include sibling section when restaurant has no group."""
    restaurant = MagicMock()
    restaurant.name = "Demo Bistro"
    restaurant.city = "Valencia"
    restaurant.address = "Calle Mayor 5"
    restaurant.postal_code = "46001"
    restaurant.phone = None
    restaurant.cuisine_type = "tapas"
    restaurant.price_range = 2
    restaurant.website = None
    restaurant.reservation_policy = None
    restaurant.cancellation_policy = None
    restaurant.deposit_required = False
    restaurant.deposit_amount_cents = 0
    restaurant.whatsapp_claude_branding = False
    restaurant.whatsapp_greeting = None
    restaurant.group_id = None
    restaurant.hours = []

    db = MagicMock()

    with patch(
        "app.services.concierge_service.get_group_siblings_context", return_value=[]
    ):
        prompt = build_system_prompt(restaurant, db)

    assert "Test Market" not in prompt


def test_availability_response_has_group_alternatives_field():
    """AvailabilityResponse schema has group_alternatives field."""
    from app.schemas.availability import AvailabilityResponse
    from datetime import date as date_type

    r = AvailabilityResponse(
        restaurant_id="r1",
        date=date_type(2026, 8, 1),
        party_size=2,
        slots=[],
        group_alternatives=[],
    )
    assert r.group_alternatives == []
