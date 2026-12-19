"""A page on another website must not be able to act as a logged-in owner.

The session cookie is `SameSite=None` (`routers/auth.py`), so the browser
attaches it to requests that ANY site triggers. CORS does not stop those
requests: a plain HTML form POST — or a `fetch()` whose body carries no
Content-Type — is a "simple request", sent without a preflight. CORS only
withholds the response, after the handler has already run.

The write under test switches the restaurant's WhatsApp assistant on
(`POST /restaurants/{id}/settings`): a refused request must leave it off.

Every request here authenticates with the cookie ONLY — never a Bearer
header — because the cookie is the one credential a foreign page can make the
browser send. The cookie is taken from the API's own Set-Cookie, so renaming
it on the auth side cannot leave these tests passing against a check that no
longer looks at the right cookie.
"""

import pytest

from app.core import csrf
from app.core.config import settings
from app.models.restaurant import Restaurant

WEB_ORIGIN = "https://app.example.com"
FOREIGN_ORIGIN = "https://evil.example"
SWITCH_ON = '{"whatsapp_enabled": true}'


@pytest.fixture(autouse=True)
def deployed_origins(monkeypatch):
    """The web app on its own domain, calling the API from the same site."""
    monkeypatch.setattr(
        settings, "CORS_ORIGINS", f"{WEB_ORIGIN},https://www.app.example.com"
    )
    monkeypatch.setattr(settings, "PUBLIC_URL", WEB_ORIGIN)


def _session_cookie(res) -> str:
    """`name=value` exactly as the API set it."""
    set_cookie = res.headers.get("set-cookie")
    assert set_cookie, "the auth endpoint no longer sets a session cookie"
    return set_cookie.split(";", 1)[0]


@pytest.fixture()
def owner(client, db):
    res = client.post(
        "/auth/register",
        json={
            "email": "res-csrf@example.com",
            "password": "TestPass123!",
            "full_name": "Restaurant Owner",
            "role": "restaurant_admin",
        },
    )
    assert res.status_code == 201, res.text
    client.cookies.clear()  # only the explicit header may carry the session
    created = client.post(
        "/restaurants",
        json={
            "name": "Demo Bistro",
            "cuisine_type": "other",
            "price_range": 2,
            "address": "1 Example Street",
            "city": "Springfield",
            "postal_code": "00001",
        },
        headers={"Authorization": f"Bearer {res.json()['access_token']}"},
    )
    assert created.status_code == 201, created.text
    restaurant = db.get(Restaurant, created.json()["id"])
    return _session_cookie(res), restaurant


def _switch_on(client, cookie, restaurant, **headers):
    """A typeless body: what a foreign `fetch()` can send without a preflight."""
    return client.post(
        f"/restaurants/{restaurant.id}/settings",
        content=SWITCH_ON,
        headers={"Cookie": cookie, **headers},
    )


def _is_on(db, restaurant) -> bool:
    db.refresh(restaurant)
    return restaurant.whatsapp_enabled


class TestForeignPagesCannotWriteAsTheOwner:
    def test_foreign_page_cannot_change_the_settings(self, client, db, owner):
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin=FOREIGN_ORIGIN)

        assert res.status_code == 403, res.text
        assert _is_on(db, restaurant) is False

    def test_null_origin_is_refused(self, client, db, owner):
        """What a sandboxed iframe, or a page with a no-referrer policy, sends."""
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin="null")

        assert res.status_code == 403, res.text
        assert _is_on(db, restaurant) is False

    def test_foreign_referer_is_refused_when_no_origin_is_sent(self, client, db, owner):
        cookie, restaurant = owner

        res = _switch_on(
            client, cookie, restaurant, Referer=f"{FOREIGN_ORIGIN}/free-coupons"
        )

        assert res.status_code == 403, res.text
        assert _is_on(db, restaurant) is False

    def test_a_wildcard_cors_setting_does_not_open_the_door(
        self, client, db, monkeypatch, owner
    ):
        """Nothing stops CORS_ORIGINS being `*` in the environment. That must
        not quietly turn this check into "every site is allowed"."""
        monkeypatch.setattr(settings, "CORS_ORIGINS", "*")
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin=FOREIGN_ORIGIN)

        assert res.status_code == 403, res.text
        assert _is_on(db, restaurant) is False

    def test_foreign_page_cannot_patch_the_owners_profile(self, client, db, owner):
        """Non-POST writes need a CORS preflight, so today CORS stops them too —
        but only while CORS_ORIGINS is a real list. With `*` and credentials,
        Starlette reflects ANY origin on the preflight, and this check is the
        only thing left. It must not be narrowed to POST."""
        cookie, restaurant = owner

        res = client.patch(
            "/auth/me",
            json={"phone": "+34 600 000 000"},
            headers={"Cookie": cookie, "Origin": FOREIGN_ORIGIN},
        )

        assert res.status_code == 403, res.text
        db.refresh(restaurant.owner)
        assert restaurant.owner.phone is None


class TestLegitimateRequestsStillWork:
    """Each of these fails if the check refuses too much — the failure mode
    that would take the owner's own dashboard, the mobile app or the booking
    widget offline."""

    def test_the_dashboard_can_still_write(self, client, db, owner):
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin=WEB_ORIGIN)

        assert res.status_code == 200, res.text
        assert _is_on(db, restaurant) is True

    def test_the_dashboard_origin_matches_despite_a_trailing_slash_in_config(
        self, client, db, monkeypatch, owner
    ):
        monkeypatch.setattr(settings, "CORS_ORIGINS", f"{WEB_ORIGIN}/")
        monkeypatch.setattr(settings, "PUBLIC_URL", f"{WEB_ORIGIN}/")
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin=WEB_ORIGIN)

        assert res.status_code == 200, res.text
        assert _is_on(db, restaurant) is True

    def test_the_dashboard_still_works_when_cors_is_a_wildcard(
        self, client, db, monkeypatch, owner
    ):
        """The other half of the wildcard case: ignoring `*` must not lock the
        real dashboard out of every write."""
        monkeypatch.setattr(settings, "CORS_ORIGINS", "*")
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant, Origin=WEB_ORIGIN)

        assert res.status_code == 200, res.text
        assert _is_on(db, restaurant) is True

    def test_same_site_referer_passes_when_no_origin_is_sent(self, client, db, owner):
        cookie, restaurant = owner

        res = _switch_on(
            client, cookie, restaurant, Referer=f"{WEB_ORIGIN}/dashboard/settings"
        )

        assert res.status_code == 200, res.text
        assert _is_on(db, restaurant) is True

    def test_clients_that_send_neither_header_are_left_alone(self, client, db, owner):
        """No Origin and no Referer means no browser page sent it — the Expo
        app (whose native HTTP stack can carry the cookie too), a server-side
        render, curl. A browser cannot be made to drop Origin on a
        cross-site POST, so refusing these would protect nobody."""
        cookie, restaurant = owner

        res = _switch_on(client, cookie, restaurant)

        assert res.status_code == 200, res.text
        assert _is_on(db, restaurant) is True

    def test_reads_are_never_refused(self, client, owner):
        cookie, restaurant = owner

        res = client.get(
            f"/restaurants/{restaurant.id}/settings",
            headers={"Cookie": cookie, "Origin": FOREIGN_ORIGIN},
        )

        assert res.status_code == 200, res.text


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        # Path and query dropped, host lower-cased: a Referer names the same origin.
        (
            "https://App.Example.COM/dashboard?x=1",
            "https://app.example.com",
        ),
        # Userinfo is not the host: this is evil.example, whatever it starts with.
        ("https://app.example.com@evil.example/pwn", "https://evil.example"),
        # A non-default port is part of the origin.
        ("http://localhost:3001/", "http://localhost:3001"),
        # ...including port 0, which must not collapse into the bare host.
        ("https://app.example.com:0", "https://app.example.com:0"),
    ],
)
def test_origin_is_reduced_to_scheme_host_and_port(header, expected):
    assert csrf._origin(header) == expected
