"""Bounded retries for outbound email (Resend) and WhatsApp (Twilio) sends.

Both sends run inside the request that triggered them (a booking, a
cancellation), so the waits stay short: at most two retries, 2 s of waiting in
all. Each provider decides which failures are safe to retry; see the callers.
"""

from __future__ import annotations

import time

# Seconds to wait before the 2nd and the 3rd attempt.
RETRY_DELAYS: tuple[float, ...] = (0.5, 1.5)
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1

# Twilio statuses that prove the message was not created. A 500 is left out:
# Twilio may fail after creating the message, and a retry would send it twice.
TWILIO_RETRYABLE_STATUSES = frozenset({429, 502, 503, 504})

_sleep = time.sleep


def resend_status_is_retryable(status_code: int) -> bool:
    """Resend sends are idempotent (Idempotency-Key), so any 429 or 5xx is."""
    return status_code == 429 or status_code >= 500


def wait_before_attempt(attempt: int) -> None:
    """Wait before attempt number `attempt` (1-based); the first never waits."""
    if attempt > 1:
        _sleep(RETRY_DELAYS[attempt - 2])
