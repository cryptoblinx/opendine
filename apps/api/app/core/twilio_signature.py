"""Twilio request signature validation, shared by every Twilio webhook.

Lived in `webhooks_whatsapp.py` until voice needed the same check. Copying it
would mean two copies drifting apart, and this one is security-relevant: it is
the only thing stopping a forged request from driving the concierge.

The call stream's WebSocket handshake is checked here too, for the same reason.
"""

from __future__ import annotations

from urllib.parse import unquote_plus

from fastapi import Request

from app.core.config import settings


def validate_twilio_signature(request: Request, body: bytes) -> bool:
    """Validate a Twilio webhook signature. True if valid, or validation is off."""
    if not settings.TWILIO_AUTH_TOKEN:
        # Fail closed: only skip signature validation in explicit debug mode.
        # This is independent of ENVIRONMENT, so a prod deploy with a
        # misconfigured/unset ENVIRONMENT still rejects forged inbound requests.
        return bool(settings.DEBUG)

    from twilio.request_validator import RequestValidator

    validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)
    signature = request.headers.get("X-Twilio-Signature", "")

    # Behind a reverse proxy the scheme is http internally but Twilio signs with
    # https. Reconstruct the canonical URL using X-Forwarded-Proto if present.
    url = str(request.url)
    forwarded_proto = request.headers.get("X-Forwarded-Proto")
    if forwarded_proto and url.startswith("http://"):
        url = "https://" + url[len("http://") :]

    # Parse form params from body
    params: dict[str, str] = {}
    for pair in body.decode("utf-8").split("&"):
        if "=" in pair:
            key, value = pair.split("=", 1)
            params[unquote_plus(key)] = unquote_plus(value)

    return validator.validate(url, params, signature)


def validate_twilio_websocket(signature: str, url: str) -> bool:
    """Validate a WebSocket handshake's signature. True if valid, or validation is off.

    Twilio signs the handshake like any webhook, over the URL it was told to
    connect to: a handshake is a GET, so there are no parameters. `url` must be
    that URL exactly as the TwiML gave it, never one rebuilt from the request,
    whose scheme the proxy rewrites and whose Host header the client chooses.
    Twilio documents that a voice WSS handshake may be signed over the URL with
    a trailing "/", so both forms are accepted.
    """
    if not settings.TWILIO_AUTH_TOKEN:
        # Fail closed, exactly as validate_twilio_signature does.
        return bool(settings.DEBUG)

    from twilio.request_validator import RequestValidator

    validator = RequestValidator(settings.TWILIO_AUTH_TOKEN)
    return any(validator.validate(signed, {}, signature) for signed in (url, url + "/"))
