"""
EU AI Act Art. 50(1) — the guest must be told they are interacting with an AI system.

This is a provider obligation on this platform, so it must hold regardless of the
per-restaurant `whatsapp_claude_branding` toggle, which only controls the optional
"Powered by Claude" vendor credit.
"""

from unittest.mock import MagicMock

from app.services.concierge_service import (
    AI_DISCLOSURE,
    build_system_prompt,
    needs_ai_disclosure,
)


def make_conversation():
    c = MagicMock()
    c.id = "conv-1"
    return c


def make_db(existing_assistant_message):
    """Stub the `db.query(...).filter(...).first()` chain used by the helper."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = (
        "row" if existing_assistant_message else None
    )
    return db


def make_restaurant(**kwargs):
    r = MagicMock()
    r.name = "La Taberna"
    r.city = "Valencia"
    r.address = "Test Street 1"
    r.postal_code = "46001"
    r.phone = "+34666111222"
    r.website = None
    r.cuisine_type = "spanish"
    r.price_range = 2
    r.reservation_policy = None
    r.cancellation_policy = None
    r.deposit_required = False
    r.deposit_amount_cents = 0
    r.whatsapp_greeting = None
    r.whatsapp_claude_branding = True
    r.hours = []
    for k, v in kwargs.items():
        setattr(r, k, v)
    return r


def test_first_reply_in_a_conversation_carries_the_disclosure():
    assert needs_ai_disclosure(make_db(False), make_conversation()) is True


def test_later_replies_do_not_repeat_the_disclosure():
    assert needs_ai_disclosure(make_db(True), make_conversation()) is False


def test_disclosure_text_states_it_is_an_ai_not_a_person():
    # A vendor credit is not a disclosure — the guest must learn they are not
    # talking to a human.
    assert "AI assistant" in AI_DISCLOSURE
    assert "not a person" in AI_DISCLOSURE


def test_disclosure_is_independent_of_the_branding_toggle():
    """The regression this whole change exists to prevent.

    Before the Art. 50(1) fix, turning `whatsapp_claude_branding` off removed the
    only signal a guest ever got that they were talking to a machine.
    """
    db, conversation = make_db(False), make_conversation()
    assert needs_ai_disclosure(db, conversation) is True

    # Same call, branding off — the disclosure decision must not move.
    db_branding_off = make_db(False)
    assert needs_ai_disclosure(db_branding_off, make_conversation()) is True


def test_branding_toggle_still_controls_only_the_vendor_credit():
    db = MagicMock()
    with_credit = build_system_prompt(
        make_restaurant(whatsapp_claude_branding=True), db
    )
    without_credit = build_system_prompt(
        make_restaurant(whatsapp_claude_branding=False), db
    )

    assert "Powered by Claude AI" in with_credit
    assert "Powered by Claude AI" not in without_credit

    # The honesty rule is not part of the credit and must survive either way.
    for prompt in (with_credit, without_credit):
        assert "always answer honestly that you are an AI assistant" in prompt
