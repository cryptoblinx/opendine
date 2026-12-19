"""The concierge only trusts a phone number the channel itself proved.

An account's phone is typed by its owner (signup, profile) and never
verified, so it proves nothing. Before this fix the WhatsApp and voice
concierge matched the caller to ANY account with that phone: anyone who put
another person's number on their profile became that person's concierge
identity, saw their WhatsApp bookings in /reservations/me and could cancel
them. Now the concierge only ever uses the placeholder account it created
itself for that number (unusable password, nobody can log into it).
"""

from app.services.concierge_service import find_or_create_user
from app.services.concierge_tools import is_whatsapp_placeholder
from tests.conftest import DINER_DATA

VICTIM_PHONE = "+34611222333"


def test_a_phone_set_on_the_profile_never_makes_that_account_the_whatsapp_diner(
    client, db, diner_headers
):
    res = client.patch("/auth/me", json={"phone": VICTIM_PHONE}, headers=diner_headers)
    assert res.status_code == 200, res.text

    caller = find_or_create_user(db, VICTIM_PHONE)

    assert is_whatsapp_placeholder(caller)
    assert caller.email != DINER_DATA["email"]


def test_a_phone_given_at_signup_never_makes_that_account_the_whatsapp_diner(
    client, db
):
    res = client.post("/auth/register", json={**DINER_DATA, "phone": VICTIM_PHONE})
    assert res.status_code == 201, res.text

    caller = find_or_create_user(db, VICTIM_PHONE)

    assert is_whatsapp_placeholder(caller)
    assert caller.email != DINER_DATA["email"]


def test_the_same_number_keeps_its_placeholder_even_beside_a_registered_account(
    client, db, diner_headers
):
    first = find_or_create_user(db, VICTIM_PHONE)  # the real owner wrote first
    client.patch("/auth/me", json={"phone": VICTIM_PHONE}, headers=diner_headers)

    assert find_or_create_user(db, VICTIM_PHONE).id == first.id
