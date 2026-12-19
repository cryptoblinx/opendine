"""
Timezone utilities.

Every 'today' and 'now' for a restaurant is the restaurant's own: its
``timezone`` column. Anything missing or invalid falls back to the instance
default (DEFAULT_TIMEZONE), which is also the zone of every date computed
without a restaurant.

``_utc_now`` is the only place that reads the wall clock, so a test can pin
one instant and every clock below agrees on it.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import settings

_UTC = ZoneInfo("UTC")


def _zone(name: str | None, fallback: ZoneInfo) -> ZoneInfo:
    if not isinstance(name, str) or not name:
        return fallback
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return fallback


DEFAULT_TZ = _zone(settings.DEFAULT_TIMEZONE, _UTC)


def _utc_now() -> datetime:
    """The current instant, timezone-aware, in UTC."""
    return datetime.now(_UTC)


def default_now() -> datetime:
    """The current datetime in the instance's default zone."""
    return _utc_now().astimezone(DEFAULT_TZ)


def default_today() -> date:
    """Today's date in the instance's default zone (may differ from UTC late at night)."""
    return default_now().date()


def restaurant_tz(restaurant: object) -> ZoneInfo:
    """The restaurant's zone; the default zone when it has none or an invalid one."""
    return _zone(getattr(restaurant, "timezone", None), DEFAULT_TZ)


def restaurant_now(restaurant: object) -> datetime:
    """The current datetime where the restaurant is."""
    return _utc_now().astimezone(restaurant_tz(restaurant))


def restaurant_today(restaurant: object) -> date:
    """Today's date where the restaurant is."""
    return restaurant_now(restaurant).date()
