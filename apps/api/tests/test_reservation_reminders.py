"""The day before a booking, at 10:00 restaurant time, the diner gets one reminder.

`send_reservation_reminder` once existed with no caller, so no reminder ever
went out. The agreed rules:

- 10:00 on the day before, on the restaurant's own clock (Madrid or Muscat);
- not for a booking made less than 12 hours earlier: its confirmation just
  arrived;
- email, app push and the in-app notice only. No WhatsApp: a message the diner
  did not start needs a Meta-approved template, and without one Twilio refuses
  it. No SMS, which costs money;
- one reminder per booking, ever: it is marked before it is sent, so a restart
  or a failed send never sends it again;
- off until RESERVATION_REMINDERS_ENABLED is set.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

import app.core.timezone as timezone_module
from app.core.config import settings
from app.core.security import hash_password
from app.models.notification import Notification
from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.user import User
from app.services import reminder_jobs

MADRID = ZoneInfo("Europe/Madrid")
MUSCAT = ZoneInfo("Asia/Muscat")
UTC = ZoneInfo("UTC")
TODAY = date(2026, 12, 1)
TOMORROW = TODAY + timedelta(days=1)


@pytest.fixture()
def reminders_on(monkeypatch):
    monkeypatch.setattr(settings, "RESERVATION_REMINDERS_ENABLED", True)


@pytest.fixture()
def sent(monkeypatch) -> dict[str, list]:
    """Records what each channel would have sent."""
    from app.services import email_service, notification_service, whatsapp_service

    channels: dict[str, list] = {"email": [], "whatsapp": [], "push": []}
    monkeypatch.setattr(
        email_service,
        "_send_email",
        lambda **kw: channels["email"].append(kw["event"]) or True,
    )
    monkeypatch.setattr(
        whatsapp_service, "_send", lambda *a, **kw: channels["whatsapp"].append(a)
    )
    monkeypatch.setattr(
        notification_service,
        "_send_expo_push",
        lambda token, *a: channels["push"].append(token),
    )
    return channels


def _at(day: date, hh_mm: str, tz: ZoneInfo = MADRID) -> datetime:
    moment = datetime.combine(day, time.fromisoformat(hh_mm), tzinfo=tz)
    return moment.astimezone(UTC)


def _booking(
    db,
    restaurant_id: str,
    *,
    day: date = TOMORROW,
    status: str = "confirmed",
    made_at: datetime | None = None,
) -> Reservation:
    diner = User(
        email=f"comensal.{db.query(User).count()}@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Ana Comensal",
        role="diner",
        is_active=True,
        phone="+34600111222",
        expo_push_token="ExponentPushToken[test]",
    )
    db.add(diner)
    db.flush()
    booking = Reservation(
        restaurant_id=restaurant_id,
        user_id=diner.id,
        party_size=2,
        reservation_date=day,
        reservation_start=time(21, 0),
        reservation_end=time(22, 30),
        status=status,
        source="web",
        created_at=made_at or _at(TODAY - timedelta(days=3), "12:00"),
    )
    db.add(booking)
    db.commit()
    return booking


def _reminders(db) -> int:
    return db.query(Notification).filter_by(type="reservation_reminder").count()


def _run(db, moment: datetime) -> int:
    return reminder_jobs.send_due_reminders(db, now=moment)


class TestTheReminder:
    def test_goes_out_at_ten_the_day_before(self, db, restaurant, reminders_on, sent):
        _booking(db, restaurant["id"])

        assert _run(db, _at(TODAY, "10:00")) == 1

        assert _reminders(db) == 1
        assert sent["email"] == ["reservation_reminder"]
        assert sent["push"] == ["ExponentPushToken[test]"]

    def test_never_goes_by_whatsapp(
        self, db, restaurant, reminders_on, sent, monkeypatch
    ):
        # Even for a restaurant whose WhatsApp concierge is on.

        monkeypatch.setattr(
            "app.services.whatsapp_service.phone_is_proven", lambda user: True
        )
        _booking(db, restaurant["id"])

        _run(db, _at(TODAY, "10:00"))

        assert sent["whatsapp"] == []

    def test_does_not_go_before_ten(self, db, restaurant, reminders_on, sent):
        _booking(db, restaurant["id"])

        assert _run(db, _at(TODAY, "09:59")) == 0
        assert sent["email"] == []

    def test_does_not_go_for_a_booking_two_days_away(
        self, db, restaurant, reminders_on, sent
    ):
        _booking(db, restaurant["id"], day=TOMORROW + timedelta(days=1))

        assert _run(db, _at(TODAY, "10:00")) == 0

    def test_is_sent_once_even_if_the_job_runs_again(
        self, db, restaurant, reminders_on, sent
    ):
        _booking(db, restaurant["id"])

        _run(db, _at(TODAY, "10:00"))
        assert _run(db, _at(TODAY, "10:15")) == 0

        assert _reminders(db) == 1
        assert sent["email"] == ["reservation_reminder"]

    def test_two_api_instances_send_it_once(
        self, db, restaurant, reminders_on, sent, monkeypatch
    ):
        # A second replica (or an overlapping deploy) read the booking before
        # the first one claimed it: it still sees it as due.
        booking = _booking(db, restaurant["id"])
        monkeypatch.setattr(reminder_jobs, "due_reminders", lambda s, now: [booking])

        _run(db, _at(TODAY, "10:00"))
        _run(db, _at(TODAY, "10:00"))

        assert sent["email"] == ["reservation_reminder"]

    def test_skips_a_booking_made_less_than_twelve_hours_ago(
        self, db, restaurant, reminders_on, sent
    ):
        _booking(db, restaurant["id"], made_at=_at(TODAY, "09:00"))

        assert _run(db, _at(TODAY, "18:00")) == 0

    def test_goes_for_a_booking_made_the_night_before(
        self, db, restaurant, reminders_on, sent
    ):
        _booking(db, restaurant["id"], made_at=_at(TODAY - timedelta(days=1), "21:00"))

        assert _run(db, _at(TODAY, "10:00")) == 1

    @pytest.mark.parametrize("status", ["cancelled", "pending", "no_show"])
    def test_only_confirmed_bookings_get_one(
        self, db, restaurant, reminders_on, sent, status
    ):
        _booking(db, restaurant["id"], status=status)

        assert _run(db, _at(TODAY, "10:00")) == 0

    def test_nothing_goes_while_the_setting_is_off(self, db, restaurant, sent):
        assert settings.RESERVATION_REMINDERS_ENABLED is False
        _booking(db, restaurant["id"])

        assert _run(db, _at(TODAY, "10:00")) == 0
        assert _reminders(db) == 0


class TestTheLog:
    """Every run leaves one line, so the log shows the loop is alive.

    A run with nothing due once wrote nothing, so "nothing to send" and "the
    loop never ran" looked the same.
    """

    @pytest.fixture()
    def lines(self, caplog):
        caplog.set_level("INFO", logger=reminder_jobs.__name__)

        def read() -> list[str]:
            return [
                r.getMessage()
                for r in caplog.records
                if r.name == reminder_jobs.__name__
            ]

        return read

    def test_a_run_with_nothing_due_still_leaves_a_line(
        self, db, restaurant, reminders_on, sent, lines
    ):
        _run(db, _at(TODAY, "10:00"))

        assert lines() == ["Reservation reminders sent count=0 due=0"]

    def test_the_line_counts_what_was_due_and_what_went(
        self, db, restaurant, reminders_on, sent, lines
    ):
        _booking(db, restaurant["id"])

        _run(db, _at(TODAY, "10:00"))

        assert lines() == ["Reservation reminders sent count=1 due=1"]

    def test_stays_quiet_while_the_setting_is_off(self, db, restaurant, sent, lines):
        _run(db, _at(TODAY, "10:00"))

        assert lines() == []


@pytest.fixture()
def own_db():
    """A database with real commits and rollbacks, and one restaurant.

    conftest's session undoes the whole test on rollback(), bookings included;
    the job rolls back after a failed send. In production each tick has its
    own session, so a rollback ends only that tick's transaction.
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.core.database import Base

    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as db:
        owner = User(email="dueno@example.com", hashed_password="x", full_name="Dueño")
        db.add(owner)
        db.flush()
        venue = Restaurant(
            owner_id=owner.id,
            slug="casa-pepe",
            name="Casa Pepe",
            address="Calle Mayor 1",
            city="Valencia",
            postal_code="46001",
        )
        db.add(venue)
        db.commit()
        yield db, venue.id
    engine.dispose()


class TestAFailedSend:
    def test_is_not_tried_again(self, own_db, reminders_on, monkeypatch):
        db, venue_id = own_db
        booking_id = _booking(db, venue_id).id
        attempts = []

        def broken(session, reservation):
            attempts.append(reservation.id)
            raise RuntimeError("provider down")

        monkeypatch.setattr(reminder_jobs, "send_reservation_reminder", broken)

        _run(db, _at(TODAY, "10:00"))
        _run(db, _at(TODAY, "10:15"))

        assert attempts == [booking_id]
        assert db.get(Reservation, booking_id).reminder_sent_at is not None

    def test_that_breaks_the_session_does_not_stop_the_next_one(
        self, own_db, reminders_on, sent, monkeypatch
    ):
        db, venue_id = own_db
        first_id = _booking(db, venue_id).id
        _booking(db, venue_id)
        real_send = reminder_jobs.send_reservation_reminder

        def send(session, reservation):
            if reservation.id == first_id:
                session.add(Notification(user_id=None, type="x", title="x", body="x"))
                session.flush()  # IntegrityError: the session now needs a rollback
            return real_send(session, reservation)

        monkeypatch.setattr(reminder_jobs, "send_reservation_reminder", send)

        assert _run(db, _at(TODAY, "10:00")) == 1
        assert sent["email"] == ["reservation_reminder"]


class TestAMuscatRestaurant:
    @pytest.fixture()
    def dubai(self, db, restaurant):
        row = db.get(Restaurant, restaurant["id"])
        row.timezone = "Asia/Muscat"
        db.commit()
        return restaurant

    def test_reminds_at_ten_dubai_time(self, db, dubai, reminders_on, sent):
        _booking(db, dubai["id"])

        # 06:00 UTC: 10:00 in Muscat, 07:00 in Madrid.
        assert _run(db, _at(TODAY, "10:00", MUSCAT)) == 1

    def test_not_while_tomorrow_is_still_two_days_away_in_dubai(
        self, db, dubai, reminders_on, sent
    ):
        # 21:00 in Muscat the day before TODAY: the booking is two days away.
        _booking(db, dubai["id"])

        assert _run(db, _at(TODAY - timedelta(days=1), "21:00", MUSCAT)) == 0


def test_the_default_clock_is_the_shared_one(
    db, restaurant, reminders_on, sent, monkeypatch
):
    _booking(db, restaurant["id"])
    monkeypatch.setattr(timezone_module, "_utc_now", lambda: _at(TODAY, "10:00"))

    assert reminder_jobs.send_due_reminders(db) == 1


def test_the_api_starts_the_reminder_loop(monkeypatch):
    import asyncio

    from app import main

    started = []

    async def recording_loop():
        started.append(True)

    monkeypatch.setattr(reminder_jobs, "reservation_reminder_loop", recording_loop)

    async def run():
        async with main.lifespan(main.app):
            await asyncio.sleep(0)

    asyncio.run(run())

    assert started == [True]


@pytest.fixture()
def bare_reminder_logger():
    """The reminder logger as production first sees it: no handler, no level.

    Nothing in the app configures logging and uvicorn only sets up its own
    loggers, so in production every app INFO line was dropped.
    """
    import logging

    logger = logging.getLogger(reminder_jobs.__name__)
    handlers, level = logger.handlers[:], logger.level
    logger.handlers.clear()
    logger.setLevel(logging.NOTSET)
    yield logger
    logger.handlers[:] = handlers
    logger.setLevel(level)


def test_the_api_lets_the_reminder_line_reach_the_log(
    bare_reminder_logger, monkeypatch, capsys
):
    import asyncio

    from app import main

    async def idle_loop():
        return None

    monkeypatch.setattr(reminder_jobs, "reservation_reminder_loop", idle_loop)

    async def run():
        async with main.lifespan(main.app):
            await asyncio.sleep(0)

    asyncio.run(run())
    reminder_jobs.logger.info("Reservation reminders sent count=0 due=0")

    assert "Reservation reminders sent count=0 due=0" in capsys.readouterr().err


def test_only_the_reminder_logger_is_switched_on(
    bare_reminder_logger, monkeypatch, capsys
):
    # Other app INFO lines (WhatsApp sends carry full phone numbers) stay off.
    import asyncio
    import logging

    from app import main

    async def idle_loop():
        return None

    monkeypatch.setattr(reminder_jobs, "reservation_reminder_loop", idle_loop)

    async def run():
        async with main.lifespan(main.app):
            await asyncio.sleep(0)

    asyncio.run(run())
    logging.getLogger("app.services.whatsapp_service").info("WhatsApp send accepted")

    assert "WhatsApp send accepted" not in capsys.readouterr().err
