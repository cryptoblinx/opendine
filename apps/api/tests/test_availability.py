"""
Unit tests for the availability engine.
These run without a database — they test pure logic.
"""

from datetime import date, time
from unittest.mock import MagicMock

from app.services.availability import (
    get_dining_duration,
    get_slot_interval_minutes,
    get_open_ranges,
    minutes_to_time,
    time_to_minutes,
    find_available_table,
)


def make_restaurant(d12=90, d34=120, d5plus=150, hours=None):
    r = MagicMock()
    r.duration_1_2 = d12
    r.duration_3_4 = d34
    r.duration_5_plus = d5plus
    r.slot_interval_minutes = 15
    r.hours = hours or []
    return r


def make_hours(day_of_week, opens_at, closes_at, is_closed=False):
    h = MagicMock()
    h.day_of_week = day_of_week
    h.opens_at = opens_at
    h.closes_at = closes_at
    h.is_closed = is_closed
    return h


class TestDiningDuration:
    def test_small_party(self):
        r = make_restaurant()
        assert get_dining_duration(r, 1) == 90
        assert get_dining_duration(r, 2) == 90

    def test_medium_party(self):
        r = make_restaurant()
        assert get_dining_duration(r, 3) == 120
        assert get_dining_duration(r, 4) == 120

    def test_large_party(self):
        r = make_restaurant()
        assert get_dining_duration(r, 5) == 150
        assert get_dining_duration(r, 10) == 150

    def test_custom_duration(self):
        r = make_restaurant(d12=60, d34=90, d5plus=120)
        assert get_dining_duration(r, 2) == 60
        assert get_dining_duration(r, 4) == 90
        assert get_dining_duration(r, 6) == 120


class TestSlotIntervals:
    def test_uses_restaurant_configured_interval(self):
        r = make_restaurant()
        r.slot_interval_minutes = 20
        assert get_slot_interval_minutes(r) == 20

    def test_falls_back_to_default_for_invalid_values(self):
        r = make_restaurant()
        r.slot_interval_minutes = 2
        assert get_slot_interval_minutes(r) == 15
        r.slot_interval_minutes = 90
        assert get_slot_interval_minutes(r) == 15


class TestOpenRanges:
    def test_closed_day(self):
        # Monday = 0
        target = date(2026, 3, 9)  # A Monday
        r = make_restaurant(hours=[make_hours(0, None, None, is_closed=True)])
        assert get_open_ranges(r, target) == []

    def test_open_day(self):
        target = date(2026, 3, 9)  # Monday
        r = make_restaurant(hours=[make_hours(0, "13:00", "23:00")])
        ranges = get_open_ranges(r, target)
        assert len(ranges) == 1
        assert ranges[0] == (780, 1380)  # 13*60=780, 23*60=1380

    def test_no_hours_configured(self):
        target = date(2026, 3, 9)
        r = make_restaurant(hours=[])
        assert get_open_ranges(r, target) == []


class TestTimeUtils:
    def test_time_to_minutes(self):
        assert time_to_minutes(time(13, 0)) == 780
        assert time_to_minutes(time(20, 30)) == 1230

    def test_minutes_to_time(self):
        assert minutes_to_time(780) == time(13, 0)
        assert minutes_to_time(1230) == time(20, 30)


class TestFindAvailableTable:
    def test_no_conflicts(self):
        tables = [MagicMock(id="t1"), MagicMock(id="t2")]
        result = find_available_table(tables, [])
        assert result == tables[0]

    def test_all_booked(self):
        tables = [MagicMock(id="t1"), MagicMock(id="t2")]
        conflicts = [MagicMock(table_id="t1"), MagicMock(table_id="t2")]
        result = find_available_table(tables, conflicts)
        assert result is None

    def test_partial_booking(self):
        tables = [MagicMock(id="t1"), MagicMock(id="t2")]
        conflicts = [MagicMock(table_id="t1")]
        result = find_available_table(tables, conflicts)
        assert result.id == "t2"

    def test_honors_additional_blocked_table_ids(self):
        tables = [MagicMock(id="t1"), MagicMock(id="t2"), MagicMock(id="t3")]
        conflicts = [MagicMock(table_id="t1")]
        result = find_available_table(tables, conflicts, blocked_table_ids={"t1", "t2"})
        assert result.id == "t3"
