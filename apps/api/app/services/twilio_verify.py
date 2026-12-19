"""Twilio Verify: send a one-time SMS code to a diner's phone and check it.

The Twilio client is imported lazily so importing this module (and every test)
never builds one. Errors are translated to the three exceptions below so the
router never sees a Twilio type. Logs carry Twilio's error code only: its
messages can contain the phone number.
"""

from __future__ import annotations

import logging

from app.core.config import settings

logger = logging.getLogger(__name__)

# Twilio error codes. 60203 max send attempts, 60202 max check attempts,
# 20429 too many requests.
_RATE_LIMITED_CODES = {60203, 60202, 20429}
# 60200 invalid parameter (bad number), 21211 not a valid phone number,
# 60205 SMS is not supported by landline phone number.
_INVALID_PHONE_CODES = {60200, 21211, 60205}
# 20404: no pending verification (expired, already approved or never sent).
_NOT_FOUND_CODE = 20404
_HTTP_TOO_MANY_REQUESTS = 429
REQUEST_TIMEOUT_SECONDS = 10


class VerifyError(Exception):
    """Base of every error this module raises."""


class VerifyUnavailable(VerifyError):
    """Verify is not configured, unreachable, or failing on Twilio's side."""


class VerifyRateLimited(VerifyError):
    """Twilio refused because this number or account tried too often."""


class InvalidPhone(VerifyError):
    """Twilio says the number cannot receive a code."""


def is_configured() -> bool:
    return bool(
        settings.TWILIO_VERIFY_SERVICE_SID
        and settings.TWILIO_ACCOUNT_SID
        and settings.TWILIO_AUTH_TOKEN
    )


def country_allowed(phone: str) -> bool:
    """Whether `phone` (E.164) is in a country Verify may text.

    Each code is a paid SMS and signup is public, so codes go only to the
    prefixes in PHONE_VERIFY_COUNTRY_PREFIXES.
    """
    prefixes = (
        prefix.strip() for prefix in settings.PHONE_VERIFY_COUNTRY_PREFIXES.split(",")
    )
    return any(prefix and phone.startswith(prefix) for prefix in prefixes)


def _client():
    from twilio.http.http_client import TwilioHttpClient
    from twilio.rest import Client

    # Twilio's default HTTP client waits forever. A hung call would hold the
    # request (signup included) open, so every call is bounded.
    return Client(
        settings.TWILIO_ACCOUNT_SID,
        settings.TWILIO_AUTH_TOKEN,
        http_client=TwilioHttpClient(timeout=REQUEST_TIMEOUT_SECONDS),
    )


def _service():
    if not settings.TWILIO_VERIFY_SERVICE_SID:
        raise VerifyUnavailable()
    return _client().verify.v2.services(settings.TWILIO_VERIFY_SERVICE_SID)


def _translate(error: Exception) -> VerifyError:
    from twilio.base.exceptions import TwilioRestException

    if isinstance(error, TwilioRestException):
        logger.warning(
            "Twilio Verify error code=%s status=%s", error.code, error.status
        )
        if error.code in _RATE_LIMITED_CODES or error.status == _HTTP_TOO_MANY_REQUESTS:
            return VerifyRateLimited()
        if error.code in _INVALID_PHONE_CODES:
            return InvalidPhone()
        return VerifyUnavailable()
    logger.warning("Twilio Verify call failed: %s", type(error).__name__)
    return VerifyUnavailable()


def send_code(phone: str, lang: str) -> None:
    try:
        _service().verifications.create(to=phone, channel="sms", locale=lang)
    except VerifyError:
        raise
    except Exception as error:
        raise _translate(error) from None


def code_is_valid(phone: str, code: str) -> bool:
    try:
        check = _service().verification_checks.create(to=phone, code=code)
    except VerifyError:
        raise
    except Exception as error:
        if getattr(error, "code", None) == _NOT_FOUND_CODE:
            return False
        raise _translate(error) from None
    return check.status == "approved"
