"""What was agreed on the phone, in writing.

A caller booked a table, hung up — and got nothing. Nobody
remembers a phone call, and the caller has no record of what the machine said
it would do, so the booking they just made exists only in our database as far
as they can tell.

Sent only when there is something to report: a caller who hung up during the
greeting gets nothing, because a notification about nothing is spam.
"""

from datetime import date, datetime, time, timezone
from unittest.mock import patch

import pytest

from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.models.voice_call import VoiceCall
from app.models.whatsapp import WhatsAppConversation, WhatsAppMessage
from app.services.voice_summary import send_call_summary

PHONE = "+34600555666"


@pytest.fixture()
def call(db) -> VoiceCall:
    r = Restaurant(
        slug="bar-summary",
        name="Bar Summary",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    r.owner_id = "owner-summary"
    db.add(r)
    db.flush()
    conv = WhatsAppConversation(restaurant_id=r.id, customer_phone=PHONE)
    db.add(conv)
    db.flush()
    c = VoiceCall(
        restaurant_id=r.id,
        conversation_id=conv.id,
        call_sid="CA-summary",
        started_at=datetime.now(timezone.utc),
    )
    db.add(c)
    db.commit()
    return c


def _book(db, call, **kwargs) -> Reservation:
    from app.services.concierge_service import find_or_create_user

    conv = db.get(WhatsAppConversation, call.conversation_id)
    diner = find_or_create_user(db, PHONE)
    reservation = Reservation(
        restaurant_id=call.restaurant_id,
        user_id=diner.id,
        party_size=kwargs.get("party_size", 2),
        reservation_date=kwargs.get("day", date(2026, 10, 2)),
        reservation_start=kwargs.get("start", time(22, 0)),
        reservation_end=kwargs.get("end", time(23, 30)),
        status="confirmed",
        source="voice",
    )
    db.add(reservation)
    db.flush()
    conv.reservation_id = reservation.id
    db.commit()
    return reservation


class TestWhenItGoesOut:
    def test_a_booked_call_gets_a_summary(self, db, call):
        call.outcome = "reservation"
        _book(db, call)

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        send.assert_called_once()
        assert send.call_args[0][0] == PHONE

    def test_a_message_taken_gets_a_summary(self, db, call):
        call.outcome = "message"

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        send.assert_called_once()

    def test_an_abandoned_call_gets_nothing(self, db, call):
        # A notification about nothing is spam.
        call.outcome = "abandoned"

        with patch("app.services.voice_summary._send") as send:
            send_call_summary(db, call, PHONE)

        send.assert_not_called()

    def test_a_failed_call_points_at_the_chat(self, db, call):
        call.outcome = "error"

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        assert "write to us" in send.call_args[0][1].lower()


class TestTheBookingIsRepeatedBack:
    def test_it_carries_the_date_time_and_size(self, db, call):
        call.outcome = "reservation"
        _book(db, call, day=date(2026, 10, 2), start=time(22, 0), party_size=4)

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        body = send.call_args[0][1]
        assert "Friday, October 2" in body
        assert "22:00" in body
        assert "4 people" in body

    def test_a_spanish_call_gets_the_spanish_summary(self, db, call):
        call.outcome = "reservation"
        db.get(WhatsAppConversation, call.conversation_id).language = "es-ES"
        _book(db, call, day=date(2026, 10, 2), start=time(22, 0), party_size=4)

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        body = send.call_args[0][1]
        assert "viernes 2 de octubre" in body
        assert "4 personas" in body

    def test_a_missing_reservation_does_not_invent_details(self, db, call):
        # The outcome says booked and the row is gone. Say the true, vaguer
        # thing rather than a date nobody agreed to.
        call.outcome = "reservation"

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        body = send.call_args[0][1]
        assert "recorded" in body
        for month in ("January", "October", "December"):
            assert month not in body


class TestWhatItNeverSays:
    def test_it_never_promises_a_call_back(self, db, call):
        # The design rules out promising a call that nobody will make.
        call.outcome = "message"

        with patch("app.services.voice_summary._send", return_value="SM1") as send:
            send_call_summary(db, call, PHONE)

        body = send.call_args[0][1].lower()
        assert "le llamarán" not in body
        assert "le llamaremos" not in body


class TestItLandsInTheThread:
    def test_the_summary_is_stored_with_its_sid(self, db, call):
        call.outcome = "message"

        with patch("app.services.voice_summary._send", return_value="SM-sum-1"):
            send_call_summary(db, call, PHONE)

        row = (
            db.query(WhatsAppMessage)
            .filter(WhatsAppMessage.conversation_id == call.conversation_id)
            .one()
        )
        assert row.role == "assistant"
        assert row.channel == "chat"
        assert row.twilio_sid == "SM-sum-1"

    def test_a_send_failure_never_breaks_the_call(self, db, call):
        call.outcome = "reservation"
        _book(db, call)

        with patch(
            "app.services.voice_summary._send", side_effect=RuntimeError("boom")
        ):
            send_call_summary(db, call, PHONE)

        # No exception escapes, and nothing is stored as sent that was not.
        assert (
            db.query(WhatsAppMessage)
            .filter(WhatsAppMessage.conversation_id == call.conversation_id)
            .count()
            == 0
        )
