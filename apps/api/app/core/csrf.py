"""Refuse cross-site writes that ride on the session cookie.

The session cookie is `SameSite=None` (`routers/auth.py`), so the browser sends
it with requests that ANY site triggers. CORS does not stop those: an HTML form
POST, or a `fetch()` whose body has no Content-Type, is a "simple request" —
sent without a preflight, with CORS only withholding the response after the
handler has already run, and some state-changing endpoints take no body at all.

A browser always sends `Origin` on a cross-site POST ("null" when a referrer
policy or a sandboxed frame hides the real one) and a page cannot suppress it.
So an unsafe request carrying the session cookie must name an allowed origin —
in `Origin`, or in `Referer` when a browser sends no `Origin`. Requests with
neither header come from no browser page (the Expo app, a server-side render,
curl), and requests without the cookie carry no identity to abuse; both are
left alone.
"""

import logging
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import settings

logger = logging.getLogger(__name__)

# Must match the cookie `routers/auth.py` sets. tests/test_cross_site_writes.py
# reads the real Set-Cookie, so a rename there fails the tests instead of
# silently switching this check off.
SESSION_COOKIE = "access_token"

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _origin(value: str | None) -> str | None:
    """`scheme://host[:port]` of a URL, lower-cased; None if it names no host
    — which is how "null" and anything unparseable end up refused."""
    if not value:
        return None
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError:
        return None
    if not parts.hostname:
        return None
    return f"{parts.scheme}://{parts.hostname}" + (
        f":{port}" if port is not None else ""
    )


def _allowed_origins() -> set[str]:
    """Read per request, so configuration stays late-bound.

    A `*` in CORS_ORIGINS is not an origin, so `_origin` drops it instead of
    letting it allow every site. PUBLIC_URL — which every emailed link already
    depends on — keeps the real app working even then.
    """
    candidates = [*settings.cors_origins_list, settings.PUBLIC_URL]
    return {o for o in map(_origin, candidates) if o}


def is_cross_site_write(request: Request) -> bool:
    if request.method in _SAFE_METHODS or SESSION_COOKIE not in request.cookies:
        return False
    claimed = request.headers.get("origin")
    if claimed is None:
        claimed = request.headers.get("referer")
    if claimed is None:
        return False
    return _origin(claimed) not in _allowed_origins()


async def refuse_cross_site_writes(request: Request, call_next):
    if is_cross_site_write(request):
        logger.warning(
            "Refused cross-site %s %s from %s",
            request.method,
            request.url.path,
            _origin(request.headers.get("origin") or request.headers.get("referer")),
        )
        return JSONResponse(
            status_code=403, content={"detail": "Cross-site request refused"}
        )
    return await call_next(request)
