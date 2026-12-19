"""Phone number rules: every stored diner phone is E.164 (``+34612345678``)."""

import re

from app.core.config import settings

_SEPARATORS = re.compile(r"[\s\-.()]")
_E164 = re.compile(r"^\+[1-9]\d{7,14}$")
_SPAIN = "+34"
# A Spanish number is nine digits starting 6 to 9 (mobiles 6/7, landlines 8/9).
_SPANISH = re.compile(r"^\+34[6-9]\d{8}$")
# A country code typed before the number without its "+": Spain "34" plus nine
# digits, "58" plus ten. Other prefixes have no such rule.
_BARE_PREFIX = {
    "+34": re.compile(r"^34\d{9}$"),
    "+58": re.compile(r"^58\d{10}$"),
}

# The concierge's placeholder accounts use `<sha256(phone)[:16]>@wa.<domain>`.
# Anyone can compute one, so no signup or account form may take this domain.
RESERVED_EMAIL_DOMAIN = f"wa.{settings.PLACEHOLDER_EMAIL_DOMAIN}"
# Web guests' rows use `<uuid>@guest.<domain>` (app/core/guest.py).
GUEST_EMAIL_DOMAIN = f"guest.{settings.PLACEHOLDER_EMAIL_DOMAIN}"
RESERVED_EMAIL_DOMAINS = (RESERVED_EMAIL_DOMAIN, GUEST_EMAIL_DOMAIN)


def to_e164(raw: str | None, default_country_code: str | None = None) -> str | None:
    """Normalise a phone number to E.164.

    Returns None for None or blank. Separators are removed, a leading ``00``
    becomes ``+``, and a number with no ``+``/``00`` prefix takes
    ``default_country_code`` (DEFAULT_PHONE_PREFIX unless the caller knows
    better). A bare ``34`` before nine digits is taken as Spain's code; for
    other countries a local trunk ``0`` is dropped, as in ``050…``.
    A Spanish result must be nine digits starting 6 to 9.
    Raises ValueError("Invalid phone number") when the result is not E.164.
    """
    if raw is None or not raw.strip():
        return None
    if default_country_code is None:
        default_country_code = settings.DEFAULT_PHONE_PREFIX
    number = _SEPARATORS.sub("", raw)
    if number.startswith("00"):
        number = "+" + number[2:]
    elif not number.startswith("+"):
        bare = _BARE_PREFIX.get(default_country_code)
        if bare and bare.fullmatch(number):
            number = number[2:]
        elif default_country_code != _SPAIN and number.startswith("0"):
            number = number[1:]
        number = default_country_code + number
    if not _E164.fullmatch(number):
        raise ValueError("Invalid phone number")
    if number.startswith(_SPAIN) and not _SPANISH.fullmatch(number):
        raise ValueError("Invalid phone number")
    return number


def is_reserved_email(email: str) -> bool:
    """An email in a placeholder domain (concierge or web guest), which no one
    may register and the platform never writes to."""
    address = email.strip().lower()
    return any(address.endswith("@" + domain) for domain in RESERVED_EMAIL_DOMAINS)
