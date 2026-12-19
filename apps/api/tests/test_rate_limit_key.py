"""Who a per-caller rate limit counts.

An IPv4 caller has one address. An IPv6 caller is routinely handed a whole /64
(2^64 addresses) and can send every request from a new one, so per address it
would never run out of limits: IPv6 counts by /64. An IPv4 address written the
IPv6 way (::ffff:a.b.c.d) is the same caller as a.b.c.d.
"""

from starlette.requests import Request

from app.core.limiter import rate_limit_key


def _key(host: str) -> str:
    return rate_limit_key(Request({"type": "http", "client": (host, 0)}))


def test_addresses_in_one_ipv6_64_are_one_caller():
    keys = {
        _key("2001:db8:1:2::1"),
        _key("2001:db8:1:2:ffff:ffff:ffff:ffff"),
        _key("2001:DB8:1:2::ABCD"),
    }

    assert keys == {"2001:db8:1:2::/64"}


def test_different_ipv6_64s_are_different_callers():
    assert _key("2001:db8:1:2::1") != _key("2001:db8:1:3::1")


def test_an_ipv4_mapped_ipv6_address_is_its_ipv4_address():
    assert _key("::ffff:198.51.100.7") == "198.51.100.7"
    assert _key("::ffff:c633:6407") == "198.51.100.7"  # the same, in hex


def test_an_ipv4_address_is_its_own_key():
    assert _key("198.51.100.7") == "198.51.100.7"


def test_a_host_that_is_not_an_address_is_kept_as_it_is():
    assert _key("testclient") == "testclient"  # what TestClient sends
