"""The cached prefix must be byte-identical across requests.

Prompt caching is a prefix match: one changed byte anywhere before the
breakpoint invalidates the entry. The system prompt used to interpolate the
current time TO THE MINUTE in its middle, so the prefix changed every minute
and no entry could ever be read back — the failure is silent, reported only as
cache_creation_input_tokens: 0 on every request and never a hit.

These tests pin the property rather than the string: the stable block must not
move when the clock does, whatever it happens to contain.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

from app.services import concierge_service
from app.services.concierge_service import (
    build_system_blocks,
    build_system_prompt,
)


def _restaurant():
    r = MagicMock()
    r.name = "Demo Bistro"
    r.city = "Springfield"
    r.country = "ES"
    r.currency = "EUR"
    r.default_locale = "en"
    r.timezone = "Europe/Madrid"
    r.address = "1 Example Street"
    r.postal_code = "00001"
    r.phone = "+34600000001"
    r.cuisine_type = "mediterranean"
    r.price_range = 2
    r.website = None
    r.reservation_policy = None
    r.cancellation_policy = None
    r.hours = []
    r.group_id = None
    r.whatsapp_claude_branding = False
    r.whatsapp_greeting = None
    return r


@pytest.fixture()
def at_time(monkeypatch):
    """Freeze the clock, so the stable/volatile split can be observed."""

    def _set(moment: datetime):
        monkeypatch.setattr(
            concierge_service, "restaurant_now", lambda _restaurant: moment
        )

    return _set


NOON = datetime(2026, 9, 21, 12, 0, tzinfo=timezone.utc)


class TestCachedPrefixIsStable:
    def test_the_clock_does_not_move_the_cached_block(self, db, at_time):
        """The invariant. A minute later, the cached bytes must be identical."""
        at_time(NOON)
        first = build_system_blocks(_restaurant(), db)[0]["text"]

        at_time(NOON + timedelta(minutes=1))
        later = build_system_blocks(_restaurant(), db)[0]["text"]

        assert first == later

    def test_an_hour_later_too(self, db, at_time):
        at_time(NOON)
        first = build_system_blocks(_restaurant(), db)[0]["text"]

        at_time(NOON + timedelta(hours=1, minutes=37))
        later = build_system_blocks(_restaurant(), db)[0]["text"]

        assert first == later

    def test_the_cached_block_carries_no_clock_at_all(self, db, at_time):
        at_time(NOON)
        stable = build_system_blocks(_restaurant(), db)[0]["text"]

        assert "12:00" not in stable
        assert "Current date/time" not in stable


class TestBreakpointPlacement:
    def test_the_breakpoint_is_on_the_stable_block_not_the_last(self, db, at_time):
        """Marking the last block would place the breakpoint AFTER the clock.

        Each minute would then write an entry the next request could never
        read — paying the 1.25x write premium for a guaranteed miss, which
        costs more than not caching at all.
        """
        at_time(NOON)
        blocks = build_system_blocks(_restaurant(), db)

        assert blocks[0].get("cache_control") == {"type": "ephemeral"}
        assert "cache_control" not in blocks[-1]
        assert len(blocks) == 2

    def test_the_volatile_block_still_carries_the_time(self, db, at_time):
        """The model must still know what day it is — instruction 8 needs it."""
        at_time(NOON)
        volatile = build_system_blocks(_restaurant(), db)[-1]["text"]

        assert "12:00" in volatile
        assert "Madrid" in volatile


class TestNothingWasLost:
    def test_the_joined_blocks_equal_the_full_prompt(self, db, at_time):
        """Splitting must not drop or reorder content — only relocate the clock."""
        at_time(NOON)
        blocks = build_system_blocks(_restaurant(), db)
        at_time(NOON)
        whole = build_system_prompt(_restaurant(), db)

        assert "\n\n".join(b["text"] for b in blocks) == whole

    def test_the_restaurant_identity_stays_in_the_cached_half(self, db, at_time):
        at_time(NOON)
        stable = build_system_blocks(_restaurant(), db)[0]["text"]

        assert "Demo Bistro" in stable
        assert "+34600000001" in stable
