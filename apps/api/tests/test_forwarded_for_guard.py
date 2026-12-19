"""A request with more than one X-Forwarded-For line keeps none of them.

Uvicorn's ProxyHeadersMiddleware reads the headers through dict(), which keeps
only the last X-Forwarded-For line. The hosting proxy's own line may come first or last,
so with two lines the caller could make its own the one read, and choose its
own rate-limit key. The guard in front of it drops every X-Forwarded-For line
when there is more than one, and the request counts as the proxy it came from.
tests/test_client_ip_behind_proxy.py shows the same through the whole app.
"""

import anyio
import pytest

from app.core.forwarded_for import DropAmbiguousForwardedFor

FORWARDED_FOR = b"x-forwarded-for"


def _through_guard(scope: dict) -> dict:
    """The scope the next app is given."""
    seen = {}

    async def next_app(scope, receive, send):
        seen["scope"] = scope

    anyio.run(DropAmbiguousForwardedFor(next_app), scope, None, None)
    return seen["scope"]


def _scope(kind: str, headers: list[tuple[bytes, bytes]]) -> dict:
    return {"type": kind, "headers": headers, "client": ("100.64.12.34", 40000)}


@pytest.mark.parametrize("kind", ["http", "websocket"])
def test_two_lines_are_both_dropped_and_every_other_header_kept(kind):
    headers = [
        (b"host", b"api.example"),
        (FORWARDED_FOR, b"203.0.113.9, 198.51.100.1"),
        (b"x-forwarded-proto", b"https"),
        (FORWARDED_FOR, b"192.0.2.1"),
    ]
    as_received = list(headers)

    seen = _through_guard(_scope(kind, headers))

    assert seen["headers"] == [
        (b"host", b"api.example"),
        (b"x-forwarded-proto", b"https"),
    ]
    assert seen["client"] == ("100.64.12.34", 40000)
    assert headers == as_received  # a new list: the one received is untouched


@pytest.mark.parametrize("kind", ["http", "websocket"])
def test_one_line_passes_untouched(kind):
    scope = _scope(kind, [(b"host", b"api.example"), (FORWARDED_FOR, b"192.0.2.1")])

    assert _through_guard(scope) is scope


def test_lines_are_counted_whatever_the_case_of_their_name():
    # Servers lower-case header names, but a line the guard cannot see is a
    # line it cannot drop.
    seen = _through_guard(
        _scope(
            "http",
            [(b"X-Forwarded-For", b"203.0.113.9"), (FORWARDED_FOR, b"192.0.2.1")],
        )
    )

    assert seen["headers"] == []


def test_lifespan_passes_through():
    scope = {"type": "lifespan"}  # carries no headers at all

    assert _through_guard(scope) is scope
