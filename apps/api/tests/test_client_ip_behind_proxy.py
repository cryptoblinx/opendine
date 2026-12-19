"""Rate limits count each caller, not the reverse proxy.

Behind a reverse proxy every request reaches the API from the proxy's address.
Uvicorn trusts X-Forwarded-For only from 127.0.0.1 by default, so
`request.client` was the proxy, and each "per IP" limit was a bucket shared by
every caller who came through it: a stranger, or a scanner, could spend a
diner's five logins a minute.

The suite trusts 100.64.0.0/10 (TRUSTED_PROXY_CIDRS, set in conftest.py). Proxies
disagree on X-Forwarded-For (some append the caller's address to whatever the
caller sent; some replace the header), so these tests hold under both: the
caller is the rightmost address outside the trusted network, and nothing a
caller writes into the header earns a new limit (not a second X-Forwarded-For
line, not a new IPv6 address from its own /64).

Once limits see real callers, a limit that must count something else says so:
clock-in/out by PIN counts the worker whose PIN is tried, from any address.
"""

import anyio
import httpx
import pytest
from twilio.request_validator import RequestValidator

from app.core.config import settings
from app.core.limiter import limiter
from app.main import app
from tests.hiring import hire

PROXY = ("100.64.12.34", 40000)  # the reverse proxy, as the app sees it
OUTSIDER = ("203.0.113.50", 40000)  # a peer that is not the proxy
LOGIN_LIMIT = 5  # /auth/login allows five a minute per caller
LOGIN = {"email": "nadie@example.com", "password": "Wrong-pass-1"}
TWILIO_TOKEN = "test-token-not-real"


@pytest.fixture(autouse=True)
def live_limiter(client):
    """The suite switches the limiter off; these tests are about it.

    Requesting `client` puts the database override in place for /auth/login.
    """
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = False


def _send(peer, requests: list[tuple[str, str, dict]]) -> list[httpx.Response]:
    """Send each (method, path, httpx arguments) from `peer`, the address the
    app's socket sees."""

    async def run() -> list[httpx.Response]:
        transport = httpx.ASGITransport(app=app, client=peer)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://api.example"
        ) as http:
            return [
                await http.request(method, path, **kwargs)
                for method, path, kwargs in requests
            ]

    return anyio.run(run)


def _post(peer, path: str, requests: list[dict]) -> list[int]:
    """POST each request from `peer`; the status codes, in order."""
    responses = _send(peer, [("POST", path, request) for request in requests])
    return [response.status_code for response in responses]


def _logins(peer, forwarded_for: list[str]) -> list[int]:
    return _post(
        peer,
        "/auth/login",
        [
            {
                "json": LOGIN,
                "headers": {"X-Forwarded-For": xff, "X-Forwarded-Proto": "https"},
            }
            for xff in forwarded_for
        ],
    )


SPENT = [401] * LOGIN_LIMIT + [429]


def test_each_caller_behind_the_proxy_gets_its_own_limit():
    first = _logins(PROXY, ["198.51.100.1"] * (LOGIN_LIMIT + 1))
    second = _logins(PROXY, ["198.51.100.2"])

    assert first == SPENT
    assert second == [401]  # was 429: the proxy's shared bucket was spent


def test_another_proxy_hop_on_the_right_is_skipped():
    # the proxy may add one of its own hops after the caller's address.
    first = _logins(PROXY, ["198.51.100.1, 100.64.9.9"] * (LOGIN_LIMIT + 1))
    second = _logins(PROXY, ["198.51.100.2, 100.64.9.9"])

    assert first == SPENT
    assert second == [401]


def test_addresses_the_caller_wrote_buy_no_new_limit():
    # If the proxy appends, everything left of the caller's real address is the
    # caller's own invention: a new fake address each time must not reset the
    # count. Trusting every proxy ("*") would take the leftmost and fail this.
    forged = [f"203.0.113.{i}, 198.51.100.1" for i in range(LOGIN_LIMIT + 1)]

    assert _logins(PROXY, forged) == SPENT


def test_claiming_to_be_a_proxy_hop_does_not_help_either():
    forged = [
        f"203.0.113.{i}, 100.64.0.1, 198.51.100.1" for i in range(LOGIN_LIMIT + 1)
    ]

    assert _logins(PROXY, forged) == SPENT


def test_a_request_that_did_not_come_through_the_proxy_keeps_its_own_address():
    # Only the proxy's network may speak for someone else.
    forged = [f"198.51.100.{i}" for i in range(LOGIN_LIMIT + 1)]

    assert _logins(OUTSIDER, forged) == SPENT


# ─── the proxy's network is 100.64.0.0/10, and no wider ─────────────────────────
# That is 100.64.0.0 to 100.127.255.255. Its neighbours in 100.0.0.0/8 are
# ordinary addresses: trusting them would let anyone there speak for others.


def test_the_top_of_proxys_network_is_proxy_too():
    top = ("100.127.255.254", 40000)

    first = _logins(top, ["198.51.100.1"] * (LOGIN_LIMIT + 1))
    second = _logins(top, ["198.51.100.2"])

    assert first == SPENT
    assert second == [401]


@pytest.mark.parametrize("peer_host", ["100.24.1.1", "100.63.255.255", "100.128.0.1"])
def test_a_peer_just_outside_proxys_network_speaks_only_for_itself(peer_host):
    forged = [f"198.51.100.{i}" for i in range(LOGIN_LIMIT + 1)]

    assert _logins((peer_host, 40000), forged) == SPENT


def test_a_hop_just_outside_proxys_network_is_the_caller():
    # 100.24.1.1 is the rightmost address outside the proxy's network, so it is
    # the caller, and whatever stands to its left is not looked at.
    forged = [f"198.51.100.{i}, 100.24.1.1" for i in range(LOGIN_LIMIT + 1)]

    assert _logins(PROXY, forged) == SPENT


# ─── Two X-Forwarded-For lines ────────────────────────────────────────────────
# Uvicorn reads the headers through dict(), which keeps only the last line.
# the proxy's line may come first or last, so the caller could make its own line
# the one read: with two lines, neither is believed.

TWO_LINES = {
    # the proxy appended the caller's address to the first line; the caller sent
    # a second line of its own, which is the one dict() keeps.
    "appended-then-extra-line": ("203.0.113.{i}, 198.51.100.1", "192.0.2.{i}"),
    # the proxy's own line first, the caller's after it.
    "proxy-line-first": ("198.51.100.1", "192.0.2.{i}"),
}


@pytest.mark.parametrize("lines", list(TWO_LINES.values()), ids=list(TWO_LINES))
def test_two_forwarded_for_lines_buy_no_new_limit(lines):
    requests = [
        {
            "json": LOGIN,
            "headers": [("X-Forwarded-For", line.format(i=i)) for line in lines],
        }
        for i in range(LOGIN_LIMIT + 1)
    ]

    # Every one of them counts as the proxy itself, never as an address the
    # caller chose.
    assert _post(PROXY, "/auth/login", requests) == SPENT


# ─── IPv6 ─────────────────────────────────────────────────────────────────────


def test_an_ipv6_caller_is_counted_by_its_64():
    # An IPv6 caller is handed a whole /64 and can use a new address for every
    # request; a limit per address would be no limit at all.
    one_caller = [f"2001:db8:1:2::{i:x}" for i in range(1, LOGIN_LIMIT + 2)]

    assert _logins(PROXY, one_caller) == SPENT
    assert _logins(PROXY, ["2001:db8:1:3::1"]) == [401]  # the next /64 is not


# ─── The scheme ───────────────────────────────────────────────────────────────


def test_behind_the_proxy_the_request_is_https():
    # the proxy ends TLS and calls us over http, saying X-Forwarded-Proto: https.
    # Starlette answers /restaurants/ with a redirect built from the request's
    # own URL, so its Location shows the scheme the app believes.
    (redirect,) = _send(
        PROXY,
        [
            (
                "GET",
                "/restaurants/",
                {
                    "headers": {
                        "X-Forwarded-For": "198.51.100.1",
                        "X-Forwarded-Proto": "https",
                    }
                },
            )
        ],
    )

    assert redirect.status_code == 307
    assert redirect.headers["location"] == "https://api.example/restaurants"


def _smoke_call(signature: str) -> int:
    params = {"CallSid": "CA-proxy", "From": "+34600000000"}
    return _post(
        PROXY,
        "/webhooks/voice/smoke",
        [
            {
                "data": params,
                "headers": {
                    "X-Forwarded-For": "54.172.60.1",
                    "X-Forwarded-Proto": "https",
                    "X-Twilio-Signature": signature,
                },
            }
        ],
    )[0]


def test_twilio_signatures_still_validate_behind_the_proxy(monkeypatch):
    # Twilio signs the https URL it called. The signature check turns http into
    # https itself when X-Forwarded-Proto is present, so this passes with or
    # without the proxy middleware: it pins that the check still matches now
    # that the request already is https (the test above proves that part).
    monkeypatch.setattr(settings, "TWILIO_AUTH_TOKEN", TWILIO_TOKEN)
    params = {"CallSid": "CA-proxy", "From": "+34600000000"}
    signed = RequestValidator(TWILIO_TOKEN).compute_signature(
        "https://api.example/webhooks/voice/smoke", params
    )

    assert _smoke_call(signed) == 200
    assert _smoke_call("forged") == 403  # the check is live, not skipped


# ─── Clock-in/out by PIN counts the worker, not the address ───────────────────
# These two endpoints need no login, only a worker's four-digit PIN, and they
# allow five tries a minute. Per address, someone with many addresses would get
# five more tries at the same PIN from each one. Per worker, they get five.

PIN = "4321"
WRONG_PIN = "0000"
PIN_LIMIT = 5
RESTAURANT_ADDRESS = "198.51.100.77"  # the restaurant's one public address
TRIES_SPENT = [401] * PIN_LIMIT + [429]


@pytest.fixture()
def workers(client, owner_headers, restaurant) -> dict[str, str]:
    """Two workers with a PIN each: name -> the path of their own clock."""
    restaurant_id = restaurant["id"]
    paths = {}
    for name in ("ana", "beto"):
        staff_id, _ = hire(
            client,
            owner_headers,
            restaurant_id,
            email=f"{name}@example.com",
            full_name=name.title(),
        )
        pin_set = client.post(
            f"/restaurants/{restaurant_id}/staff/{staff_id}/pin",
            json={"pin": PIN},
            headers=owner_headers,
        )
        assert pin_set.status_code == 204, pin_set.text
        paths[name] = f"/restaurants/{restaurant_id}/staff/{staff_id}"
    return paths


def _pin_tries(tries: list[tuple[str, str]], pin: str = WRONG_PIN) -> list[int]:
    """POST `pin` to each (path, caller's address), through the proxy's proxy."""
    responses = _send(
        PROXY,
        [
            (
                "POST",
                path,
                {"json": {"pin": pin}, "headers": {"X-Forwarded-For": caller}},
            )
            for path, caller in tries
        ],
    )
    return [response.status_code for response in responses]


def test_a_workers_pin_tries_count_together_from_any_address(workers):
    clock_in = workers["ana"] + "/clock-in-pin"
    tries = [(clock_in, f"198.51.100.{i}") for i in range(1, PIN_LIMIT + 2)]

    assert _pin_tries(tries) == TRIES_SPENT


def test_clocking_in_and_out_share_a_workers_five_tries(workers):
    # Both check the PIN before anything else, so both are ways to guess it.
    ana = workers["ana"]
    tries = [
        (ana + "/clock-in-pin", RESTAURANT_ADDRESS),
        (ana + "/clock-out-pin", RESTAURANT_ADDRESS),
    ] * 3

    assert _pin_tries(tries) == TRIES_SPENT


def test_one_spent_worker_does_not_stop_the_next_at_the_same_address(workers):
    # Closing time: everyone clocks from the restaurant's one public address.
    ana = _pin_tries(
        [(workers["ana"] + "/clock-in-pin", RESTAURANT_ADDRESS)] * (PIN_LIMIT + 1)
    )
    beto = _pin_tries(
        [(workers["beto"] + "/clock-in-pin", RESTAURANT_ADDRESS)], pin=PIN
    )

    assert ana == TRIES_SPENT
    assert beto == [200]
