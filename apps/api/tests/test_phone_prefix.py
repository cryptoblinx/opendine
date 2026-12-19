"""A number without a country code takes the restaurant's edition prefix."""

import pytest

from app.core.phone import to_e164


def test_spain_unchanged():
    assert to_e164("612345678") == "+34612345678"
    assert to_e164("34612345678") == "+34612345678"


def test_uae_prefix_for_a_bare_number():
    assert to_e164("501234567", "+971") == "+971501234567"


def test_uae_local_trunk_zero_is_dropped():
    assert to_e164("050 123 4567", "+971") == "+971501234567"


def test_an_explicit_country_code_wins():
    assert to_e164("+34612345678", "+971") == "+34612345678"


def test_spanish_rule_still_applies_to_spanish_numbers():
    with pytest.raises(ValueError):
        to_e164("+34123")


def test_venezuela_local_mobile_drops_the_trunk_zero():
    assert to_e164("0414 1234567", "+58") == "+584141234567"


def test_venezuela_bare_country_code_is_not_doubled():
    assert to_e164("584141234567", "+58") == "+584141234567"


def test_venezuela_landline_with_area_code():
    assert to_e164("0212-5551234", "+58") == "+582125551234"


def test_venezuela_bare_58_is_not_stripped_for_other_prefixes():
    assert to_e164("584141234567", "+971") == "+971584141234567"
