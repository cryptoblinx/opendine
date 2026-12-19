"""The day-before booking reminder, sent at 10:00 on the restaurant's clock.

Rules (see tests/test_reservation_reminders.py):

- a confirmed booking for tomorrow gets one reminder from 10:00 restaurant
  time, unless it was made less than 12 hours earlier and
  its confirmation just arrived;
- email, app push and the in-app notice; no WhatsApp and no SMS (see
  notification_service.send_reservation_reminder);
- `reminder_sent_at` is set and committed before sending, so a restart, a
  second run or a failed send never sends it again;
- nothing at all while RESERVATION_REMINDERS_ENABLED is off (the default).
"""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.core import timezone as clock
from app.core.config import settings
from app.models.reservation import Reservation
from app.services.notification_service import send_reservation_reminder

logger = logging.getLogger(__name__)

REMINDER_HOUR = 10
FRESH_BOOKING = timedelta(hours=12)
LOOP_SECONDS = 15 * 60


def _aware(moment: datetime) -> datetime:
    """SQLite hands back naive datetimes; they were stored in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _is_due(reservation: Reservation, now: datetime) -> bool:
    local_now = now.astimezone(clock.restaurant_tz(reservation.restaurant))
    if reservation.reservation_date != local_now.date() + timedelta(days=1):
        return False
    if local_now.hour < REMINDER_HOUR:
        return False
    return now - _aware(reservation.created_at) >= FRESH_BOOKING


def due_reminders(db: Session, now: datetime) -> list[Reservation]:
    # "Tomorrow" somewhere is at most two days after today in UTC (time zones
    # are at most 14 hours ahead of UTC), so this window holds every candidate; _is_due decides.
    utc_today = now.astimezone(timezone.utc).date()
    candidates = (
        db.query(Reservation)
        .options(joinedload(Reservation.restaurant), joinedload(Reservation.user))
        .filter(
            Reservation.status == "confirmed",
            Reservation.reminder_sent_at.is_(None),
            Reservation.reservation_date.between(
                utc_today, utc_today + timedelta(days=2)
            ),
        )
        .all()
    )
    return [r for r in candidates if _is_due(r, now)]


def _claim(db: Session, reservation_id: str, now: datetime) -> bool:
    """Mark the reminder sent, unless someone already did. Commits.

    One conditional UPDATE, so two API instances (a second replica, a deploy
    overlapping the old instance) can never both claim the same booking.
    """
    claimed = db.execute(
        update(Reservation)
        .where(
            Reservation.id == reservation_id,
            Reservation.reminder_sent_at.is_(None),
        )
        .values(reminder_sent_at=now)
        .execution_options(synchronize_session=False)
    ).rowcount
    db.commit()
    return claimed == 1


def send_due_reminders(db: Session, now: datetime | None = None) -> int:
    """Send every reminder now due; returns how many were sent."""
    if not settings.RESERVATION_REMINDERS_ENABLED:
        return 0
    now = now or clock._utc_now()
    sent = 0
    due = due_reminders(db, now)
    for reservation in due:
        reservation_id = reservation.id
        if not _claim(db, reservation_id, now):
            continue  # another API instance got there first
        try:
            send_reservation_reminder(db, reservation)
            sent += 1
        except Exception:
            # A send that broke the session must not stop the next booking.
            db.rollback()
            logger.exception("Reminder failed reservation_id=%s", reservation_id)
    # Every run, even with nothing due: the line is how the log shows the loop
    # is alive.
    logger.info("Reservation reminders sent count=%d due=%d", sent, len(due))
    return sent


def show_lines_in_log() -> None:
    """Let this module's INFO lines reach the console.

    Nothing in this app configures logging and uvicorn only sets up its own
    loggers, so app INFO lines are dropped. Only this logger is switched on:
    other modules' INFO lines carry diners' phone numbers.
    """
    if logger.handlers:
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s:     %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


async def reservation_reminder_loop() -> None:
    """Background loop started in main.py's lifespan, next to the other loops."""
    from app.core.database import SessionLocal

    def _tick() -> None:
        with SessionLocal() as db:
            send_due_reminders(db)

    while True:
        await asyncio.sleep(LOOP_SECONDS)
        try:
            # The email and push calls block: keep them off the event loop.
            await asyncio.to_thread(_tick)
        except Exception:
            logger.exception("Reservation reminder loop iteration failed")
