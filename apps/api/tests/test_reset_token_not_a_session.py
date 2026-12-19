"""A password-reset link never opens a session, and it works once.

decode_token accepted any token signed with the app's key. The reset link's
token has no "ver", which decode_token read as 0, so it worked as a login for
every user who had never reset a password (token_version 0), by Bearer header
and by cookie. And nothing tied the link to the password it resets, so it
stayed usable for its full 30 minutes after being used.
"""

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import pytest
from jose import jwt

import app.routers.auth as auth_router
from app.core.config import settings
from app.core.security import decode_token

OWNER = {
    "email": "reset-owner@example.com",
    "password": "StrongPass1!",
    "full_name": "Reset Owner",
    "role": "diner",
}


def _register(client) -> str:
    res = client.post("/auth/register", json=OWNER)
    assert res.status_code == 201
    return res.json()["user"]["id"]


def _login_token(client) -> str:
    res = client.post(
        "/auth/login",
        json={"email": OWNER["email"], "password": OWNER["password"]},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def _emailed_reset_token(client, monkeypatch) -> str:
    """Ask for a reset link the way a user does and return the token it carries."""
    sent_urls: list[str] = []
    monkeypatch.setattr(
        auth_router,
        "email_password_reset",
        lambda to_email, reset_url, lang="es": sent_urls.append(reset_url),
    )
    res = client.post("/auth/forgot-password", json={"email": OWNER["email"]})
    assert res.status_code == 200
    assert len(sent_urls) == 1
    return parse_qs(urlparse(sent_urls[0]).query)["token"][0]


def _signed(claims: dict) -> str:
    """A token signed with the app's own key, carrying exactly these claims."""
    now = datetime.now(timezone.utc)
    payload = {"exp": now + timedelta(minutes=30), "iat": now, **claims}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def _me(client, token: str, *, as_cookie: bool = False):
    client.cookies.clear()  # drop the session cookie that register/login set
    if as_cookie:
        return client.get("/auth/me", headers={"Cookie": f"access_token={token}"})
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


class TestResetLinkIsNotASession:
    def test_reset_token_as_bearer_is_refused(self, client, monkeypatch):
        _register(client)
        token = _emailed_reset_token(client, monkeypatch)
        assert _me(client, token).status_code == 401

    def test_reset_token_as_cookie_is_refused(self, client, monkeypatch):
        _register(client)
        token = _emailed_reset_token(client, monkeypatch)
        assert _me(client, token, as_cookie=True).status_code == 401

    def test_decode_token_refuses_a_reset_token(self, client, monkeypatch):
        # get_current_user and get_optional_user both trust decode_token, so
        # the refusal has to live there, not in one of them.
        _register(client)
        token = _emailed_reset_token(client, monkeypatch)
        assert decode_token(token) is None

    @pytest.mark.parametrize(
        "token_type", ["password_reset", "invite", "email_verification"]
    )
    def test_any_token_with_a_type_is_refused(self, client, token_type):
        # Session tokens carry no "type"; every other kind of token carries
        # one. A new kind of token is refused without anyone listing it here.
        user_id = _register(client)
        token = _signed({"sub": user_id, "ver": 0, "type": token_type})
        assert _me(client, token).status_code == 401

    def test_token_without_a_version_is_refused(self, client):
        user_id = _register(client)
        token = _signed({"sub": user_id})
        assert _me(client, token).status_code == 401


class TestSessionsStillWork:
    def test_login_token_works_as_bearer(self, client):
        _register(client)
        assert _me(client, _login_token(client)).status_code == 200

    def test_login_token_works_as_cookie(self, client):
        _register(client)
        assert _me(client, _login_token(client), as_cookie=True).status_code == 200


class TestResetLinkWorksOnce:
    def test_used_link_is_refused_and_the_first_password_stands(
        self, client, monkeypatch
    ):
        _register(client)
        token = _emailed_reset_token(client, monkeypatch)

        first = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "FirstNew1!"},
        )
        assert first.status_code == 200
        second = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "SecondNew1!"},
        )
        assert second.status_code == 400

        def login(password: str) -> int:
            return client.post(
                "/auth/login", json={"email": OWNER["email"], "password": password}
            ).status_code

        assert login("FirstNew1!") == 200
        assert login("SecondNew1!") == 401

    def test_a_new_link_works_after_a_completed_reset(self, client, monkeypatch):
        # The completed reset bumped token_version; the next link must carry
        # the new version, or nobody could ever reset a second time.
        _register(client)
        first = _emailed_reset_token(client, monkeypatch)
        assert (
            client.post(
                "/auth/reset-password",
                json={"token": first, "new_password": "FirstNew1!"},
            ).status_code
            == 200
        )

        second = _emailed_reset_token(client, monkeypatch)
        assert (
            client.post(
                "/auth/reset-password",
                json={"token": second, "new_password": "SecondNew1!"},
            ).status_code
            == 200
        )
        login = client.post(
            "/auth/login", json={"email": OWNER["email"], "password": "SecondNew1!"}
        )
        assert login.status_code == 200
