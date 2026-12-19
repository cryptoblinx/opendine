from fastapi import FastAPI, Request
from fastapi.openapi.utils import get_openapi
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from contextlib import asynccontextmanager
from functools import cache
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from app.core.config import settings
from app.core.csrf import refuse_cross_site_writes
from app.core.forwarded_for import DropAmbiguousForwardedFor
from app.core.limiter import limiter
from app.routers import (
    agent,
    auth,
    restaurants,
    tables,
    availability,
    reservations,
    waitlist,
    reviews,
    admin,
    staff_ops,
    host_board,
    guest_profiles,
)
from app.routers import guest_reservations as guest_reservations_router
from app.routers import webhooks_whatsapp
from app.routers import webhooks_voice
from app.routers import voice_stream
from app.routers import support
from app.routers import groups as groups_router
from app.routers import daily_menu as daily_menu_router
from app.routers import takeaway_orders as takeaway_orders_router
from app.routers import takeaway_auth as takeaway_auth_router
from app.routers import discovery as discovery_router
from app.routers import corrections as corrections_router
from app.routers import inspection as inspection_router
from app.routers import takeaway_stats as takeaway_stats_router
from app.routers import demo as demo_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    from app.services import reminder_jobs

    # Does nothing while RESERVATION_REMINDERS_ENABLED is off.
    reminder_jobs.show_lines_in_log()
    reminder_task = asyncio.create_task(reminder_jobs.reservation_reminder_loop())
    yield
    reminder_task.cancel()
    try:
        await asyncio.gather(reminder_task, return_exceptions=True)
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=f"{settings.APP_NAME}: restaurant reservations and operations API",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# ─── Rate Limit State & Error Handler ─────────────────────────────────────────

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

# ─── Middleware ────────────────────────────────────────────────────────────────


async def _security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if not settings.DEBUG:
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains"
        )
    return response


# Registered before _security_headers so that its 403 still gets those headers
# (a later add_middleware wraps an earlier one).
app.add_middleware(BaseHTTPMiddleware, dispatch=refuse_cross_site_writes)
app.add_middleware(BaseHTTPMiddleware, dispatch=_security_headers)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "Accept-Language",
        "X-Requested-With",
    ],
)

# Who the caller is.
#
# Behind a reverse proxy, request.client is the proxy, and every "per IP" rate
# limit would be shared by everyone. TRUSTED_PROXY_CIDRS lists the addresses
# your proxy reaches the API from; X-Forwarded-For is trusted only from those,
# and request.client becomes the rightmost address outside them. Never "*":
# uvicorn then takes the leftmost entry, which the caller can write.
#
# After changing it, check it: send one request with no X-Forwarded-For, one
# with a forged address in it, and one with two lines of it. The access log
# must show your own public address for each. A forged address means the
# setting is too broad.
#
# Outermost but for the guard below, so every middleware and route sees the
# caller. tests/test_client_ip_behind_proxy.py pins the app's side of this.
app.add_middleware(
    ProxyHeadersMiddleware, trusted_hosts=settings.trusted_proxy_cidrs_list
)
# Added after, so it runs before: two X-Forwarded-For lines would let the
# caller choose the one uvicorn reads (app/core/forwarded_for.py).
app.add_middleware(DropAmbiguousForwardedFor)

# ─── Routers ──────────────────────────────────────────────────────────────────

app.include_router(agent.router)
app.include_router(auth.router)
app.include_router(restaurants.router)
app.include_router(tables.router)
app.include_router(availability.router)
# Before reservations.router: its /{reservation_id} routes must not see "guest".
app.include_router(guest_reservations_router.router)
app.include_router(reservations.router)
app.include_router(waitlist.router)
app.include_router(reviews.router)
app.include_router(admin.router)
app.include_router(staff_ops.router)
app.include_router(host_board.router)
app.include_router(guest_profiles.router)
app.include_router(webhooks_whatsapp.router)
app.include_router(webhooks_voice.router)
app.include_router(voice_stream.router)
app.include_router(support.router)
app.include_router(groups_router.router)
app.include_router(daily_menu_router.router, prefix="/api/v1")
app.include_router(takeaway_orders_router.router, prefix="/api/v1")
app.include_router(takeaway_auth_router.router)
app.include_router(discovery_router.router, prefix="/api/v1")
app.include_router(corrections_router.router)
app.include_router(inspection_router.router)
app.include_router(takeaway_stats_router.router)
app.include_router(demo_router.router, prefix="/api/v1")


# ─── Health ───────────────────────────────────────────────────────────────────


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "version": settings.APP_VERSION}


@app.get("/", tags=["system"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
    }


@app.get("/.well-known/ai-plugin.json", include_in_schema=False)
def ai_plugin():
    return {
        "schema_version": "v1",
        "name_for_human": f"{settings.APP_NAME} Restaurant Booking",
        "name_for_model": "restaurant_booking",
        "description_for_human": f"Book tables at {settings.APP_NAME} restaurants.",
        "description_for_model": (
            f"Check availability and book reservations at restaurants using {settings.APP_NAME}. "
            "Always confirm party size, date, time, and guest contact details before booking. "
            "Call check_availability first, then book_reservation with an available slot."
        ),
        "api": {
            "type": "openapi",
            "url": f"{settings.API_URL}/openapi.json",
        },
        "auth": {"type": "user_http", "authorization_type": "bearer"},
        "contact_email": settings.SUPPORT_EMAIL,
    }


if not settings.DEBUG:

    @cache
    def _agent_openapi() -> dict:
        return get_openapi(
            title=settings.APP_NAME,
            version=settings.APP_VERSION,
            description=f"{settings.APP_NAME}: booking endpoints for AI agents",
            routes=agent.router.routes,
        )

    @app.get("/openapi.json", include_in_schema=False)
    def agent_openapi():
        # The plugin manifest above points AI agents here, so this stays public,
        # but it describes only the booking endpoints they call, not the whole
        # API. The full description needs DEBUG, like /docs. Built once, as
        # FastAPI's own /openapi.json is.
        return _agent_openapi()
