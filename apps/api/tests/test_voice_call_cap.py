"""200 answered calls a month, per restaurant.

A flat fee against unbounded minutes is a bet against the customer's own
volume. The cap was 200 while the cost per call was the published rate; early
usage showed WhatsApp calls cost far less than that, so it went up — to 500,
then 800. That ran on Google's voice. Since the switch to ElevenLabs Twilio
bills ConversationRelay at the published 0,07 $/min, about 0,16 $ a call, so
it is back to 200. Past the cap the caller hears a recorded
message pointing to WhatsApp, not the agent: tests/test_voice_incoming_twiml.py.
"""

from datetime import datetime, timezone

import pytest

from app.models.restaurant import Restaurant
from app.models.voice_call import VoiceCall
from app.services import voice_call_service as svc


@pytest.fixture()
def restaurant(db) -> Restaurant:
    r = Restaurant(
        slug="bar-cap",
        name="Bar Cap",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    r.owner_id = "owner-cap"
    db.add(r)
    db.commit()
    return r


def _calls(db, restaurant, count: int, when: datetime | None = None) -> None:
    stamp = when.isoformat() if when else "now"
    for i in range(count):
        db.add(
            VoiceCall(
                restaurant_id=restaurant.id,
                call_sid=f"CA{stamp}{i}",
                started_at=when or datetime.now(timezone.utc),
            )
        )
    db.commit()


class TestTheCap:
    def test_the_cap_is_two_hundred(self):
        assert svc.MONTHLY_CALL_CAP == 200

    def test_a_month_of_two_hundred_calls_is_capped(self, db, restaurant):
        _calls(db, restaurant, 200)

        assert svc.is_capped(db, restaurant.id) is True

    def test_the_last_call_under_the_cap_is_still_allowed(self, db, restaurant):
        _calls(db, restaurant, svc.MONTHLY_CALL_CAP - 1)

        assert svc.calls_this_month(db, restaurant.id) == svc.MONTHLY_CALL_CAP - 1
        assert svc.is_capped(db, restaurant.id) is False

    def test_the_first_call_over_the_cap_is_capped(self, db, restaurant):
        _calls(db, restaurant, svc.MONTHLY_CALL_CAP)

        assert svc.is_capped(db, restaurant.id) is True

    def test_last_month_does_not_count(self, db, restaurant):
        _calls(
            db,
            restaurant,
            svc.MONTHLY_CALL_CAP,
            when=datetime(2026, 9, 15, tzinfo=timezone.utc),
        )

        assert svc.calls_this_month(db, restaurant.id) == 0
        assert svc.is_capped(db, restaurant.id) is False

    def test_another_restaurant_does_not_count(self, db, restaurant):
        other = Restaurant(
            slug="bar-cap-other",
            name="Other",
            address="Test Street 2",
            city="Valencia",
            postal_code="46001",
        )
        other.owner_id = "owner-cap"
        db.add(other)
        db.commit()
        _calls(db, other, svc.MONTHLY_CALL_CAP)

        assert svc.is_capped(db, restaurant.id) is False


class TestStartingAndFinishing:
    def test_starting_a_call_records_it(self, db, restaurant):
        call = svc.start_call(db, restaurant, None, "CA-new")

        assert call.restaurant_id == restaurant.id
        assert call.call_sid == "CA-new"
        assert call.ended_at is None

    def test_a_capped_call_is_marked_as_such(self, db, restaurant):
        _calls(db, restaurant, svc.MONTHLY_CALL_CAP)
        call = svc.start_call(db, restaurant, None, "CA-capped")

        assert call.capped is True

    def test_an_uncapped_call_is_not_marked(self, db, restaurant):
        call = svc.start_call(db, restaurant, None, "CA-uncapped")

        assert call.capped is False

    def test_the_same_call_sid_is_never_recorded_twice(self, db, restaurant):
        first = svc.start_call(db, restaurant, None, "CA-dup")
        second = svc.start_call(db, restaurant, None, "CA-dup")

        # Twilio retries webhooks; a retry must not burn a second call of the cap.
        assert second.id == first.id
        assert svc.calls_this_month(db, restaurant.id) == 1

    def test_finishing_records_the_outcome(self, db, restaurant):
        call = svc.start_call(db, restaurant, None, "CA-finish")
        svc.finish_call(db, call, "reservation")

        assert call.outcome == "reservation"
        assert call.ended_at is not None
