"""A request with more than one X-Forwarded-For line keeps none of them.

Uvicorn's ProxyHeadersMiddleware reads the request headers through dict(), so
of several X-Forwarded-For lines it sees only the last. The reverse proxy's own line may
come first or last, so with two lines a caller could make its own line the one
read, and choose its own rate-limit key. A request with more than one line
therefore loses them all and counts as the proxy it came from: never an address
the caller wrote. One line, the normal case, passes untouched.

main.py adds this after ProxyHeadersMiddleware, which in Starlette means it runs
first. tests/test_forwarded_for_guard.py and tests/test_client_ip_behind_proxy.py
pin it.
"""

from starlette.types import ASGIApp, Receive, Scope, Send

FORWARDED_FOR = b"x-forwarded-for"


def _is_forwarded_for(name: bytes) -> bool:
    # ASGI servers lower-case header names; a line this missed would be a line
    # it could not drop.
    return name.lower() == FORWARDED_FOR


class DropAmbiguousForwardedFor:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            headers = scope["headers"]
            lines = sum(1 for name, _ in headers if _is_forwarded_for(name))
            if lines > 1:
                # A new scope and a new list: what the server handed us stays
                # as it was.
                scope = {
                    **scope,
                    "headers": [
                        (name, value)
                        for name, value in headers
                        if not _is_forwarded_for(name)
                    ],
                }
        await self.app(scope, receive, send)
