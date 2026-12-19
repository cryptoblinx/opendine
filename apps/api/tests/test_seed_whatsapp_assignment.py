"""Assigning a WhatsApp number must satisfy BOTH uniqueness constraints.

whatsapp_numbers is strictly 1:1: unique on phone_number AND on restaurant_id.
The seed script failed in production twice for want of holding both in mind —
it searched by restaurant_id and died on uq_whatsapp_numbers_phone, was fixed
to search by phone_number, and then died on uq_whatsapp_numbers_restaurant
because the restaurant already had a row from the previous run.

Both failures share a shape: a branch that was reasoned about rather than
executed. So these drive the real session and commit, because an assignment
that satisfies one constraint and violates the other looks completely correct
until flush.
"""

from app.models.restaurant import Restaurant
from app.models.whatsapp import WhatsAppNumber
from scripts.seed_whatsapp import assign_whatsapp_number

SANDBOX = "+14155238886"
SENDER = "+15553122033"


def _restaurant(db, slug: str) -> Restaurant:
    r = Restaurant(
        owner_id=f"owner-{slug}",
        slug=slug,
        name=slug.replace("-", " ").title(),
        cuisine_type="other",
        price_range=1,
        address="",
        city="Valencia",
        postal_code="46001",
        approval_status="approved",
        restaurant_type="reservations",
        whatsapp_enabled=True,
    )
    db.add(r)
    db.flush()
    return r


def _assign(db, restaurant, number) -> str:
    action = assign_whatsapp_number(db, restaurant, number)
    db.commit()  # the constraints only speak at flush
    return action


def _row_for(db, number):
    return (
        db.query(WhatsAppNumber).filter(WhatsAppNumber.phone_number == number).first()
    )


class TestAssignWhatsAppNumber:
    def test_creates_a_row_when_nothing_exists(self, db):
        bar = _restaurant(db, "bar-nuevo")

        _assign(db, bar, SENDER)

        assert _row_for(db, SENDER).restaurant_id == bar.id

    def test_reassigning_the_same_number_to_the_same_restaurant_is_idempotent(self, db):
        bar = _restaurant(db, "bar-repetido")
        _assign(db, bar, SENDER)

        _assign(db, bar, SENDER)

        rows = (
            db.query(WhatsAppNumber)
            .filter(WhatsAppNumber.restaurant_id == bar.id)
            .all()
        )
        assert len(rows) == 1
        assert rows[0].is_active is True

    def test_moves_a_restaurant_onto_a_new_number(self, db):
        """The second production failure.

        The restaurant already had a row on the sandbox number and the target had
        moved to a provisioned sender. Inserting a second row is what
        uq_whatsapp_numbers_restaurant forbids; the existing row must move.
        """
        bar = _restaurant(db, "bar-mudanza")
        _assign(db, bar, SANDBOX)

        _assign(db, bar, SENDER)

        assert _row_for(db, SANDBOX) is None
        assert _row_for(db, SENDER).restaurant_id == bar.id
        assert db.query(WhatsAppNumber).count() == 1

    def test_takes_a_number_held_by_another_restaurant(self, db):
        """The first production failure: the shared sandbox number was already
        pointed at a different restaurant."""
        incumbent = _restaurant(db, "bar-incumbent-one")
        tenant = _restaurant(db, "bar-tenant")
        _assign(db, incumbent, SANDBOX)

        action = _assign(db, tenant, SANDBOX)

        assert _row_for(db, SANDBOX).restaurant_id == tenant.id
        db.refresh(incumbent)
        # The loser must not keep advertising WhatsApp it can no longer receive.
        assert incumbent.whatsapp_enabled is False
        assert "bar-incumbent-one".replace("-", " ").title() in action

    def test_collapses_when_both_constraints_are_held_by_different_rows(self, db):
        """Both occupied at once: the hardest case and the one never exercised.

        Another restaurant holds the target number while the tenant holds a
        different one. Two rows must become one, and the freed number cannot be
        claimed before the other row is actually gone from the transaction.
        """
        incumbent = _restaurant(db, "bar-incumbent")
        tenant = _restaurant(db, "bar-tenant-two")
        _assign(db, incumbent, SENDER)
        _assign(db, tenant, SANDBOX)
        assert db.query(WhatsAppNumber).count() == 2

        _assign(db, tenant, SENDER)

        assert db.query(WhatsAppNumber).count() == 1
        assert _row_for(db, SENDER).restaurant_id == tenant.id
        assert _row_for(db, SANDBOX) is None
        db.refresh(incumbent)
        assert incumbent.whatsapp_enabled is False

    def test_the_winner_keeps_its_own_flag(self, db):
        """_release must not disable the restaurant it is assigning TO."""
        tenant = _restaurant(db, "bar-winner")
        _assign(db, tenant, SENDER)

        _assign(db, tenant, SENDER)

        db.refresh(tenant)
        assert tenant.whatsapp_enabled is True
