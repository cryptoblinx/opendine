"""
Shared pytest fixtures for the API test suite.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///./test_global.db"
# tests/test_client_ip_behind_proxy.py sends requests through a proxy in this
# range; the middleware reads the setting when the app is imported.
os.environ["TRUSTED_PROXY_CIDRS"] = "100.64.0.0/10"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401  (see below)
from app.main import app
from app.core.database import Base, get_db

# `app.models` is imported for its side effect: importing the package is what
# puts every model on `Base.metadata`. Without it the test schema is whatever
# the routers happen to import transitively, which silently omits any model no
# router reaches. `alembic/env.py` imports it for the same reason, so the test
# schema and the migration schema answer to one list.
#
from app.core.limiter import limiter

_test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(bind=_test_engine)
_TestSession = sessionmaker(bind=_test_engine, autocommit=False, autoflush=False)


@pytest.fixture()
def db():
    conn = _test_engine.connect()
    trans = conn.begin()
    session = _TestSession(bind=conn)
    yield session
    session.close()
    trans.rollback()
    conn.close()


@pytest.fixture()
def client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def disable_rate_limit():
    limiter.enabled = False
    yield
    limiter.enabled = True


@pytest.fixture(autouse=True)
def owner_self_signup_on(monkeypatch):
    """The suite builds owners through /auth/register, so the switch is on here.

    The tests of that refusal turn it off themselves.
    """
    from app.core.config import settings

    monkeypatch.setattr(settings, "OWNER_SELF_SIGNUP_ENABLED", True)


@pytest.fixture(autouse=True)
def no_retry_waits(monkeypatch):
    """Email/WhatsApp retries do not really wait in tests."""
    from app.services import outbound_retry

    monkeypatch.setattr(outbound_retry, "_sleep", lambda seconds: None)


# Use example.com which is always valid for email validators
DINER_DATA = {
    "email": "diner@example.com",
    "password": "TestPass123!",
    "full_name": "Test Diner",
    "role": "diner",
}

OWNER_DATA = {
    "email": "owner@example.com",
    "password": "TestPass123!",
    "full_name": "Restaurant Owner",
    "role": "restaurant_admin",
}


@pytest.fixture()
def diner_token(client) -> str:
    res = client.post("/auth/register", json=DINER_DATA)
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


@pytest.fixture()
def diner_headers(diner_token) -> dict:
    return {"Authorization": f"Bearer {diner_token}"}


@pytest.fixture()
def owner_token(client) -> str:
    res = client.post("/auth/register", json=OWNER_DATA)
    assert res.status_code == 201, res.text
    return res.json()["access_token"]


@pytest.fixture()
def owner_headers(owner_token) -> dict:
    return {"Authorization": f"Bearer {owner_token}"}


@pytest.fixture()
def restaurant(client, db, owner_headers):
    res = client.post(
        "/restaurants",
        json={
            "name": "Test Restaurant",
            "cuisine_type": "spanish",
            "price_range": 2,
            "address": "Test Street 1",
            "city": "Valencia",
            "postal_code": "46001",
            "tax_id": "B12345674",
        },
        headers=owner_headers,
    )
    assert res.status_code == 201, res.text
    rid = res.json()["id"]

    hrs = client.put(
        f"/restaurants/{rid}/hours",
        json=[
            {
                "day_of_week": i,
                "opens_at": "10:00",
                "closes_at": "22:00",
                "is_closed": False,
            }
            for i in range(7)
        ],
        headers=owner_headers,
    )
    assert hrs.status_code == 200, hrs.text

    tbl = client.post(
        f"/restaurants/{rid}/tables",
        json={"name": "Table 1", "min_capacity": 1, "max_capacity": 8},
        headers=owner_headers,
    )
    assert tbl.status_code == 201, tbl.text

    return client.get(f"/restaurants/{rid}").json()


@pytest.fixture()
def platform_admin(db):
    from app.core.security import hash_password
    from app.models.user import User

    admin = User(
        email="platform-admin@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Platform Admin",
        role="platform_admin",
        is_active=True,
    )
    db.add(admin)
    db.commit()
    return admin


@pytest.fixture()
def admin_auth(platform_admin) -> dict:
    from app.core.security import create_access_token

    token = create_access_token(
        platform_admin.id, token_version=platform_admin.token_version
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def audit_clock(monkeypatch):
    """Audit rows 1 ms apart, in the order they are written.

    Python 3.12 on Windows reads the wall clock in 15.6 ms steps, so two quick
    test requests can share a timestamp and the newest-first history becomes a
    coin toss. Production clocks resolve microseconds; this pins the test's
    premise, not the product's order.
    """
    import itertools
    from datetime import datetime, timedelta, timezone

    import app.models.audit_log as audit_log_module

    start = datetime.now(timezone.utc)
    ticks = itertools.count()

    class _TickingDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return start + timedelta(milliseconds=next(ticks))

    monkeypatch.setattr(audit_log_module, "datetime", _TickingDatetime)


@pytest.fixture()
def madrid_clock(monkeypatch):
    """Set what time it is in Madrid today, for the booking rules.

    A slot that has already started today can't be offered or booked, so a test
    that books today passes or fails with the time the suite happens to run.
    Call the returned function with "HH:MM" to pin the clock that availability
    and booking read.
    """
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    import app.core.timezone as timezone_module
    from app.core.timezone import DEFAULT_TZ, default_today

    def set_time(hh_mm: str, day=None) -> datetime:
        # Pass `day` when the test computed its own "today" earlier: reading
        # the date again here gives tomorrow once a run has crossed midnight.
        moment = datetime.combine(
            day or default_today(), time.fromisoformat(hh_mm), tzinfo=DEFAULT_TZ
        )
        # Pin the one wall clock every Madrid and restaurant clock reads.
        utc_moment = moment.astimezone(ZoneInfo("UTC"))
        monkeypatch.setattr(timezone_module, "_utc_now", lambda: utc_moment)
        return moment

    return set_time


@pytest.fixture()
def whatsapp_on(db, restaurant):
    """An active WhatsApp number: the AI add-on needs one."""
    from app.models.whatsapp import WhatsAppNumber

    db.add(WhatsAppNumber(restaurant_id=restaurant["id"], phone_number="+34610000199"))
    db.commit()
