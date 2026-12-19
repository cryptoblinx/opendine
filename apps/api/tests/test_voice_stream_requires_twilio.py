"""Only Twilio may open the call stream.

The socket used to accept anyone and believe the first message it was sent:
`to` chose the restaurant, `from` became the diner, and the concierge then
read, moved and cancelled that diner's bookings. Anyone who knew a
restaurant's voice number and a diner's phone number could open it themselves,
claim to be that diner, and spend the restaurant's monthly calls doing it.
Twilio was never involved.

Twilio signs the handshake the way it signs every webhook: X-Twilio-Signature,
over the URL it was told to connect to (the wss:// one in the TwiML), with no
parameters, because a handshake is a GET. These tests run the real check. The
stream's own tests in test_voice_stream.py switch it off; this file is where it
is proven.
"""

import logging
import xml.etree.ElementTree as ET
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from twilio.request_validator import RequestValidator

from app.core.config import settings
from app.main import app
from app.models.restaurant import Restaurant
from app.models.voice_call import VoiceCall
from app.models.whatsapp import WhatsAppNumber

# Not a real token: the tests sign with it and the endpoint checks with it.
TEST_AUTH_TOKEN = "test-auth-token-for-the-stream-tests"
API_URL = "https://api.example"
# What the TwiML hands Twilio for that API_URL, so what Twilio signs.
STREAM_URL = "wss://api.example/webhooks/voice/stream"
VOICE_NUMBER = "+34647732450"
DINER = "+34600444555"
POLICY_VIOLATION = 1008


@pytest.fixture()
def client(client):
    """Not entered, as in test_voice_stream.py.

    Leaving a socket then waits for the endpoint to finish, so the database is
    read after the call is filed rather than racing it.
    """
    return TestClient(app, raise_server_exceptions=True)


@pytest.fixture(autouse=True)
def twilio_account(monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", TEST_AUTH_TOKEN)
    monkeypatch.setattr(settings, "API_URL", API_URL)
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key-not-real")


@pytest.fixture()
def voice_restaurant(db) -> Restaurant:
    r = Restaurant(
        slug="bar-signed",
        name="Bar Signed",
        address="Test Street 1",
        city="Valencia",
        postal_code="46001",
    )
    r.owner_id = "owner-signed"
    db.add(r)
    db.flush()
    db.add(WhatsAppNumber(restaurant_id=r.id, phone_number=VOICE_NUMBER))
    db.commit()
    return r


def _signed(url: str, token: str = TEST_AUTH_TOKEN) -> dict:
    """The header Twilio sends: signed over `url`, with no parameters."""
    return {"X-Twilio-Signature": RequestValidator(token).compute_signature(url, {})}


def _session(db):
    """Patch in the test session: the endpoint opens its own with SessionLocal."""
    return patch("app.routers.voice_stream.SessionLocal", return_value=db)


def _concierge(reply: str = "Tenemos mesa a las 21:00."):
    return patch("app.routers.voice_stream.generate_reply", return_value=reply)


def _connect(client, headers: dict):
    return client.websocket_connect("/webhooks/voice/stream", headers=dict(headers))


def _take_a_turn(ws) -> dict:
    """Say who is calling whom, and ask for one thing."""
    ws.send_json(
        {"type": "setup", "callSid": "CA-signed", "from": DINER, "to": VOICE_NUMBER}
    )
    ws.send_json({"type": "prompt", "voicePrompt": "Cancela mi reserva del viernes"})
    return ws.receive_json()


def _call(client, headers: dict) -> dict:
    with _connect(client, headers) as ws:
        return _take_a_turn(ws)


def _assert_refused(client, db, headers: dict) -> None:
    """Refused at the handshake, before a single message is read.

    Closing before accepting makes the server answer the upgrade with 403, and
    the test client raises the close code while connecting. Accepting and then
    closing would not do: the socket would be open, however briefly. Were it
    accepted after all, the turn inside is the attack this file is about.
    """
    accepted = False
    with _session(db) as opened, _concierge("Cancelada.") as concierge:
        with pytest.raises(WebSocketDisconnect) as refused:
            with _connect(client, headers) as ws:
                accepted = True
                _take_a_turn(ws)

    assert not accepted, "the handshake was accepted"
    assert refused.value.code == POLICY_VIOLATION
    opened.assert_not_called()  # not even a database session
    concierge.assert_not_called()
    assert db.query(VoiceCall).count() == 0


class TestTwilioIsLetIn:
    def test_a_signed_handshake_gets_the_concierge(self, client, db, voice_restaurant):
        with _session(db), _concierge():
            reply = _call(client, _signed(STREAM_URL))

        assert reply["type"] == "text"
        assert reply["token"] == "Tenemos mesa a las 21:00."
        assert (
            db.query(VoiceCall).filter(VoiceCall.call_sid == "CA-signed").count() == 1
        )

    def test_a_signature_over_the_url_with_a_trailing_slash_is_accepted(
        self, client, db, voice_restaurant
    ):
        # Twilio's own advice for a voice WSS handshake that will not validate
        # is to append a "/" to the URL. Refusing that form would hang up on
        # real calls.
        with _session(db), _concierge():
            reply = _call(client, _signed(STREAM_URL + "/"))

        assert reply["type"] == "text"

    def test_the_url_checked_is_the_one_the_twiml_hands_twilio(
        self, client, db, voice_restaurant
    ):
        # Twilio signs the url attribute exactly as the TwiML wrote it. Were
        # the check ever to look at another URL, every real call would be
        # refused, and the caller would hear silence rather than an error.
        with patch(
            "app.routers.webhooks_voice.validate_twilio_signature", return_value=True
        ):
            twiml = client.post(
                "/webhooks/voice/connect",
                data={"CallSid": "CA-signed", "To": VOICE_NUMBER, "From": DINER},
            )
        relay = ET.fromstring(twiml.content).find("./Connect/ConversationRelay")
        assert relay is not None, twiml.text

        with _session(db), _concierge():
            reply = _call(client, _signed(relay.get("url")))

        assert reply["type"] == "text"


class TestNobodyElseIsLetIn:
    def test_a_handshake_without_a_signature(self, client, db, voice_restaurant):
        _assert_refused(client, db, {})

    def test_a_forged_signature(self, client, db, voice_restaurant):
        # Over the right URL, but not with this account's token.
        _assert_refused(client, db, _signed(STREAM_URL, token="somebody-elses-token"))

    def test_a_signature_that_is_not_one(self, client, db, voice_restaurant):
        _assert_refused(client, db, {"X-Twilio-Signature": "not-a-signature"})

    @pytest.mark.parametrize(
        "url",
        [
            "wss://another-host.example/webhooks/voice/stream",
            "wss://api.example/webhooks/voice/another-path",
        ],
    )
    def test_a_signature_for_another_url(self, client, db, voice_restaurant, url):
        # Genuinely Twilio's, for a socket this account opens somewhere else.
        _assert_refused(client, db, _signed(url))

    def test_the_refusal_is_logged_without_the_signature(
        self, client, db, voice_restaurant, caplog
    ):
        # The signature is the same on every call, an HMAC over a fixed URL,
        # so a logged one could be replayed for good. Above all when the one
        # refused is Twilio's own, signed over a URL this side got wrong.
        headers = _signed("wss://misconfigured.example/webhooks/voice/stream")

        with caplog.at_level(logging.WARNING, logger="app.routers.voice_stream"):
            _assert_refused(client, db, headers)

        assert [
            r
            for r in caplog.records
            if r.name == "app.routers.voice_stream" and r.levelno == logging.WARNING
        ]
        assert headers["X-Twilio-Signature"] not in caplog.text


class TestWithoutAnAuthToken:
    """Fail closed, like the HTTP webhooks: no token, no calls, unless
    DEBUG says this is a developer's machine."""

    def test_nobody_is_let_in(self, client, db, voice_restaurant, monkeypatch):
        monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")

        _assert_refused(client, db, _signed(STREAM_URL))

    def test_local_development_still_works(
        self, client, db, voice_restaurant, monkeypatch
    ):
        monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", "")
        monkeypatch.setattr(settings, "DEBUG", True)

        with _session(db), _concierge():
            reply = _call(client, {})

        assert reply["type"] == "text"
