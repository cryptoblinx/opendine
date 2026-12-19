"""Shared rate limiter instance.

Imported by both main.py (to register the exception handler) and individual
routers (to apply per-route limits via @limiter.limit() decorator).

Keeping it in a separate module avoids circular imports between main.py and
the router modules.
"""

import ipaddress

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

# An IPv6 caller is routinely handed a whole /64, 2^64 addresses to send from,
# so a limit per IPv6 address would give it a fresh limit for every request.
IPV6_CALLER_PREFIX = 64


def rate_limit_key(request: Request) -> str:
    """The caller a limit counts: its IPv4 address, or its IPv6 /64.

    An IPv4 address written the IPv6 way (::ffff:a.b.c.d) is that IPv4
    address. A host that is no address at all (TestClient's "testclient") is
    kept as it is. request.client is the caller, not the reverse proxy, because
    main.py trusts the proxy's X-Forwarded-For.
    """
    host = get_remote_address(request)
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return host
    if isinstance(address, ipaddress.IPv4Address):
        return host
    if address.ipv4_mapped is not None:
        return str(address.ipv4_mapped)
    return str(ipaddress.IPv6Network((address, IPV6_CALLER_PREFIX), strict=False))


# Only routes decorated with @limiter.limit("N/interval") (or shared_limit) are
# limited. default_limits does not apply anywhere: slowapi enforces it only
# through SlowAPIMiddleware, which main.py does not install, and a route's own
# limit replaces it. Installing that middleware would put every route under it.
limiter = Limiter(key_func=rate_limit_key, default_limits=["200/minute"])
