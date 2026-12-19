from datetime import datetime, date
from zoneinfo import ZoneInfo

import app.core.timezone as tz_utils


class _FixedSummerLateUtc(datetime):
    @classmethod
    def now(cls, tz=None):
        # 22:30 UTC on DST period -> 00:30 next day in Europe/Madrid.
        utc_now = cls(2026, 7, 5, 22, 30, tzinfo=ZoneInfo("UTC"))
        return utc_now.astimezone(tz or ZoneInfo("UTC"))


class _FixedWinterLateUtc(datetime):
    @classmethod
    def now(cls, tz=None):
        # 23:30 UTC in winter -> 00:30 next day in Europe/Madrid.
        utc_now = cls(2026, 1, 15, 23, 30, tzinfo=ZoneInfo("UTC"))
        return utc_now.astimezone(tz or ZoneInfo("UTC"))


def test_default_today_rolls_to_next_day_in_summer(monkeypatch):
    monkeypatch.setattr(tz_utils, "datetime", _FixedSummerLateUtc)
    assert tz_utils.default_today() == date(2026, 7, 6)


def test_default_today_rolls_to_next_day_in_winter(monkeypatch):
    monkeypatch.setattr(tz_utils, "datetime", _FixedWinterLateUtc)
    assert tz_utils.default_today() == date(2026, 1, 16)


# --- Restaurant clock: a zone ahead of the default -------------------------

from types import SimpleNamespace  # noqa: E402

_GULF = SimpleNamespace(timezone="Asia/Dubai")


def _pin_utc(monkeypatch, moment: datetime) -> None:
    monkeypatch.setattr(tz_utils, "_utc_now", lambda: moment)


def test_restaurant_now_dubai_at_2030_utc_is_next_day(monkeypatch):
    _pin_utc(monkeypatch, datetime(2026, 12, 1, 20, 30, tzinfo=ZoneInfo("UTC")))
    assert tz_utils.restaurant_today(_GULF) == date(2026, 12, 2)
    assert tz_utils.default_today() == date(2026, 12, 1)
    assert tz_utils.restaurant_now(_GULF).hour == 0


def test_restaurant_tz_falls_back_to_the_default_zone():
    madrid = ZoneInfo("Europe/Madrid")
    assert tz_utils.restaurant_tz(SimpleNamespace()) == madrid
    assert tz_utils.restaurant_tz(SimpleNamespace(timezone="")) == madrid
    assert tz_utils.restaurant_tz(SimpleNamespace(timezone="Not/AZone")) == madrid
    assert tz_utils.restaurant_tz(None) == madrid


# --- Restaurant clock: a zone behind the default ---------------------------

_CARACAS = SimpleNamespace(timezone="America/Caracas")


def test_restaurant_today_caracas_is_still_the_28th_at_0230_utc(monkeypatch):
    # 02:30 UTC on the 29th is 22:30 on the 28th in Caracas (UTC-4, no DST).
    _pin_utc(monkeypatch, datetime(2026, 11, 29, 2, 30, tzinfo=ZoneInfo("UTC")))
    assert tz_utils.restaurant_today(_CARACAS) == date(2026, 11, 28)
    assert tz_utils.restaurant_now(_CARACAS).hour == 22
    assert tz_utils.default_today() == date(2026, 11, 29)
