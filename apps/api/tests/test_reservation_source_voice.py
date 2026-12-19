"""A booking made by phone has to be tellable apart from one made by chat.

Without it there is no way to answer whether the phone converts better, which
is the whole reason for knowing.
"""

from datetime import date, timedelta
from pathlib import Path

from app.models.reservation import Reservation
from app.models.restaurant import Restaurant
from app.services.concierge_service import find_or_create_user
from app.services.concierge_tools import tool_create_reservation


class TestTheVoiceSource:
    def test_voice_is_an_accepted_source(self):
        column = Reservation.__table__.c.source

        assert "voice" in column.type.enums

    def test_the_existing_sources_are_untouched(self):
        column = Reservation.__table__.c.source

        for existing in (
            "app",
            "web",
            "phone",
            "walk_in",
            "staff",
            "whatsapp",
            "agent",
        ):
            assert existing in column.type.enums

    def test_voice_is_not_the_same_as_phone(self):
        # "phone" is a human answering and typing it in. "voice" is the agent
        # answering. Collapsing them would hide exactly what we are measuring.
        column = Reservation.__table__.c.source

        assert "phone" in column.type.enums
        assert "voice" in column.type.enums


class TestABookingTakenByPhoneIsMarkedAsOne:
    """The end of the thread: the channel has to survive all the way from the
    WebSocket to the row the CRM reads. Mocking `generate_reply` proves it was
    asked for; this proves it arrives.
    """

    DAY = (date.today() + timedelta(days=3)).isoformat()

    def _book(self, db, restaurant, *, source: str, phone: str):
        venue = db.get(Restaurant, restaurant["id"])
        diner = find_or_create_user(db, phone)
        result = tool_create_reservation(
            db,
            venue,
            diner,
            self.DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=True,
            source=source,
        )
        assert result.get("success"), result
        return db.get(Reservation, result["reservation_id"])

    def test_a_voice_booking_is_stored_as_voice(self, db, restaurant):
        booking = self._book(db, restaurant, source="voice", phone="+34600000801")

        assert booking.source == "voice"

    def test_a_chat_booking_is_still_stored_as_whatsapp(self, db, restaurant):
        # The default must not have drifted while threading the parameter.
        booking = self._book(db, restaurant, source="whatsapp", phone="+34600000802")

        assert booking.source == "whatsapp"

    def test_the_default_is_whatsapp_when_nobody_says(self, db, restaurant):
        venue = db.get(Restaurant, restaurant["id"])
        diner = find_or_create_user(db, "+34600000803")

        result = tool_create_reservation(
            db,
            venue,
            diner,
            self.DAY,
            "20:00",
            2,
            guest_name="Laura Martínez",
            customer_confirmed=True,
        )

        assert db.get(Reservation, result["reservation_id"]).source == "whatsapp"

    def test_the_voice_stream_asks_for_voice(self):
        # The one line that connects the socket to everything above.
        source = (
            Path(__file__).resolve().parents[1] / "app" / "routers" / "voice_stream.py"
        ).read_text(encoding="utf-8")

        assert 'source="voice"' in source


class TestTheThreeListsStayInStep:
    """The source list is written three times: the model's enum, the schema's
    Literal, and whatever the migrations have built in Postgres. Adding "voice"
    to the model and the migration was not enough — the schema rejected it at
    the door with a 422, and only an end-to-end booking caught that.

    So the invariant, not the instance: the two lists in code must agree.
    """

    def _schema_sources(self) -> set[str]:
        from typing import get_args

        from app.schemas.reservation import ReservationCreate

        annotation = ReservationCreate.model_fields["source"].annotation
        # Optional[Literal[...]] -> (Literal[...], NoneType)
        literal = next(a for a in get_args(annotation) if get_args(a))
        return set(get_args(literal))

    def test_the_schema_accepts_exactly_what_the_model_stores(self):
        model_sources = set(Reservation.__table__.c.source.type.enums)

        assert self._schema_sources() == model_sources

    def test_neither_list_is_empty(self):
        # A positive control: if the extraction above silently returned nothing,
        # the comparison would pass against another empty set.
        assert len(self._schema_sources()) >= 8
