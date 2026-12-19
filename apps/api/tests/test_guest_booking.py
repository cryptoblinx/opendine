"""Booking without an account: the public widget's guest path."""

from datetime import date, datetime, timedelta, timezone

import pytest
from jose import jwt

from app.core.config import settings
from app.core.guest import (
    GUEST_EMAIL_DOMAIN,
    WEB_GUEST_PASSWORD,
    email_recipient,
    is_web_guest,
)
from app.core.security import (
    create_access_token,
    create_guest_reservation_token,
    decode_token,
    read_guest_reservation_token,
)
from app.models.reservation import Reservation
from app.models.user import User


def future_date(days: int = 7) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def guest_body(restaurant_id: str, **overrides) -> dict:
    body = {
        "restaurant_id": restaurant_id,
        "party_size": 2,
        "reservation_date": future_date(7),
        "reservation_start": "14:00",
        "guest_name": "  Ana   García ",
        "guest_phone": "612 345 678",
        "guest_email": "ana@example.com",
        "privacy_accepted": True,
        "locale": "es",
    }
    body.update(overrides)
    return body


@pytest.fixture()
def sent_emails(monkeypatch):
    """Every email that would leave, as the kwargs given to _send_email.

    Like the real one, an email with no recipient is skipped.
    """
    import app.services.email_service as email_service

    sent: list[dict] = []

    def fake_send(**kwargs):
        if not kwargs.get("to_email"):
            return False
        sent.append(kwargs)
        return True

    monkeypatch.setattr(email_service, "_send_email", fake_send)
    return sent


@pytest.fixture(autouse=True)
def enough_tables(client, restaurant, owner_headers):
    """The shared restaurant has one table; these tests book several at once."""
    for n in range(2, 6):
        res = client.post(
            f"/restaurants/{restaurant['id']}/tables",
            json={"name": f"Table {n}", "min_capacity": 1, "max_capacity": 8},
            headers=owner_headers,
        )
        assert res.status_code == 201, res.text


def book(client, restaurant_id: str, **overrides):
    return client.post(
        "/reservations/guest", json=guest_body(restaurant_id, **overrides)
    )


def token_from_email(email: dict) -> str:
    html = email["html"]
    marker = "/cancel-booking#t="
    assert marker in html, "the confirmation carries no cancel link"
    start = html.index(marker) + len(marker)
    end = html.index('"', start)
    return html[start:end]


# ── Booking ──────────────────────────────────────────────────────────────────


class TestGuestBooks:
    def test_books_without_an_account(self, client, db, restaurant, sent_emails):
        res = book(client, restaurant["id"])

        assert res.status_code == 201, res.text
        body = res.json()
        assert body["status"] == "confirmed"
        assert body["restaurant_name"] == restaurant["name"]
        assert body["party_size"] == 2
        assert body["reservation_start"] == "14:00"
        assert body["guest_name"] == "Ana García"
        assert body["has_email"] is True

        reservation = db.get(Reservation, body["id"])
        assert reservation.source == "web"
        assert reservation.table_id is not None
        guest = db.get(User, reservation.user_id)
        assert is_web_guest(guest)
        assert guest.role == "diner"
        assert guest.full_name == "Ana García"
        assert guest.phone == "+34612345678"
        assert guest.contact_email == "ana@example.com"
        assert guest.email.endswith("@" + GUEST_EMAIL_DOMAIN)
        assert guest.phone_verified_at is None

    def test_the_response_carries_no_contact_details(self, client, restaurant):
        body = book(client, restaurant["id"]).json()
        assert "guest_phone" not in body and "guest_email" not in body
        assert "user" not in body and "user_id" not in body

    def test_email_is_optional(self, client, db, restaurant, sent_emails):
        res = book(client, restaurant["id"], guest_email=None)

        assert res.status_code == 201, res.text
        assert res.json()["has_email"] is False
        guest = db.get(User, db.get(Reservation, res.json()["id"]).user_id)
        assert guest.contact_email is None
        assert sent_emails == []

    def test_a_blank_email_counts_as_none(self, client, restaurant, sent_emails):
        res = book(client, restaurant["id"], guest_email="   ")
        assert res.status_code == 201, res.text
        assert res.json()["has_email"] is False

    def test_each_booking_is_its_own_guest(self, client, db, restaurant):
        a = book(client, restaurant["id"]).json()
        b = book(client, restaurant["id"], reservation_start="15:00").json()
        ua = db.get(Reservation, a["id"]).user_id
        ub = db.get(Reservation, b["id"]).user_id
        assert ua != ub

    def test_a_session_does_not_change_whose_booking_it_is(
        self, client, db, restaurant, diner_headers
    ):
        res = client.post(
            "/reservations/guest",
            json=guest_body(restaurant["id"]),
            headers=diner_headers,
        )
        assert res.status_code == 201, res.text
        guest = db.get(User, db.get(Reservation, res.json()["id"]).user_id)
        assert is_web_guest(guest)

    def test_english_locale_writes_the_email_in_english(
        self, client, db, restaurant, sent_emails
    ):
        book(client, restaurant["id"], locale="en")
        assert sent_emails[0]["subject"].startswith("Reservation confirmed")

    def test_other_web_locales_get_the_english_email(
        self, client, restaurant, sent_emails
    ):
        res = book(client, restaurant["id"], locale="de")
        assert res.status_code == 201, res.text
        assert sent_emails[0]["subject"].startswith("Reservation confirmed")


class TestGuestFieldsAreChecked:
    @pytest.mark.parametrize("value", [False, None, "yes"])
    def test_privacy_box_must_be_ticked(self, client, restaurant, value):
        res = book(client, restaurant["id"], privacy_accepted=value)
        assert res.status_code == 422

    def test_privacy_box_is_required(self, client, restaurant):
        body = guest_body(restaurant["id"])
        del body["privacy_accepted"]
        assert client.post("/reservations/guest", json=body).status_code == 422

    @pytest.mark.parametrize("name", ["", " ", "A", "Ana\nGarcía", "x" * 121])
    def test_name(self, client, restaurant, name):
        res = book(client, restaurant["id"], guest_name=name)
        assert res.status_code == 422

    @pytest.mark.parametrize("phone", ["", "123", "512345678", "llámame"])
    def test_phone(self, client, restaurant, phone):
        res = book(client, restaurant["id"], guest_phone=phone)
        assert res.status_code == 422

    def test_phone_is_required(self, client, restaurant):
        body = guest_body(restaurant["id"])
        del body["guest_phone"]
        assert client.post("/reservations/guest", json=body).status_code == 422

    @pytest.mark.parametrize(
        "email",
        [
            "ana",
            "ana@",
            "ana@example",
            f"x@{GUEST_EMAIL_DOMAIN}",
            "x@WA.placeholder.example.com",
        ],
    )
    def test_email(self, client, restaurant, email):
        res = book(client, restaurant["id"], guest_email=email)
        assert res.status_code == 422

    def test_errors_for_the_widget_are_readable(self, client, restaurant):
        res = book(client, restaurant["id"], guest_phone="123")
        assert "Invalid phone number" in res.text


class TestSharedBookingRules:
    def test_unknown_restaurant(self, client):
        res = book(client, "00000000-0000-0000-0000-000000000000")
        assert res.status_code == 404

    def test_past_date(self, client, restaurant):
        res = book(client, restaurant["id"], reservation_date="2020-01-01")
        assert res.status_code == 422

    def test_a_refused_booking_leaves_no_guest_behind(self, client, db, restaurant):
        before = db.query(User).count()
        # The restaurant closes at 22:00: no table at 23:30.
        res = book(client, restaurant["id"], reservation_start="23:30")
        assert res.status_code in (400, 409, 422), res.text
        assert db.query(User).count() == before

    def test_a_slot_already_started_today_is_refused(
        self, client, restaurant, madrid_clock
    ):
        # Madrid's day, not the machine's (UTC in CI, a day behind after midnight).
        day = madrid_clock("15:00").date()
        res = book(
            client,
            restaurant["id"],
            reservation_date=day.isoformat(),
            reservation_start="14:00",
        )
        assert res.status_code == 422


class TestRepeatCap:
    def test_three_per_phone_per_day_then_refused(self, client, restaurant):
        for start in ("13:00", "14:00", "15:00"):
            assert (
                book(client, restaurant["id"], reservation_start=start).status_code
                == 201
            )
        res = book(client, restaurant["id"], reservation_start="16:00")
        assert res.status_code == 429
        assert "call the restaurant" in res.json()["detail"]

    def test_the_cap_follows_the_phone_in_any_format(self, client, restaurant):
        for start, phone in (
            ("13:00", "612345678"),
            ("14:00", "+34 612 345 678"),
            ("15:00", "0034612345678"),
        ):
            assert (
                book(
                    client, restaurant["id"], reservation_start=start, guest_phone=phone
                ).status_code
                == 201
            )
        res = book(client, restaurant["id"], reservation_start="16:00")
        assert res.status_code == 429

    def test_the_cap_follows_the_email_whatever_the_capitals(self, client, restaurant):
        phones = ("611111111", "622222222", "633333333", "644444444")
        for i, start in enumerate(("13:00", "14:00", "15:00")):
            res = book(
                client,
                restaurant["id"],
                reservation_start=start,
                guest_phone=phones[i],
                guest_email="Ana@Example.com" if i else "ana@example.com",
            )
            assert res.status_code == 201
        res = book(
            client, restaurant["id"], reservation_start="16:00", guest_phone=phones[3]
        )
        assert res.status_code == 429

    def test_another_day_is_not_capped(self, client, restaurant):
        for start in ("13:00", "14:00", "15:00"):
            book(client, restaurant["id"], reservation_start=start)
        res = book(client, restaurant["id"], reservation_date=future_date(8))
        assert res.status_code == 201

    def test_cancelled_bookings_do_not_count(self, client, restaurant, sent_emails):
        for start in ("13:00", "14:00", "15:00"):
            book(client, restaurant["id"], reservation_start=start)
        token = token_from_email(sent_emails[0])
        assert (
            client.post("/reservations/guest/cancel", json={"token": token}).status_code
            == 200
        )
        res = book(client, restaurant["id"], reservation_start="16:00")
        assert res.status_code == 201


# ── The guest record is not an account and not a WhatsApp identity ──────────


class TestGuestRecord:
    def test_cannot_log_in(self, client, db, restaurant):
        res = book(client, restaurant["id"])
        guest = db.get(User, db.get(Reservation, res.json()["id"]).user_id)
        login = client.post(
            "/auth/login", json={"email": guest.email, "password": WEB_GUEST_PASSWORD}
        )
        assert login.status_code == 401

    def test_nobody_can_register_the_guest_domain(self, client):
        res = client.post(
            "/auth/register",
            json={
                "email": f"someone@{GUEST_EMAIL_DOMAIN}",
                "password": "Password123!",
                "full_name": "Someone",
            },
        )
        assert res.status_code in (400, 422)

    def test_the_concierge_never_takes_a_guest_as_the_number_owner(
        self, client, db, restaurant
    ):
        from app.services.concierge_service import find_or_create_user

        res = book(client, restaurant["id"])
        guest_id = db.get(Reservation, res.json()["id"]).user_id
        caller = find_or_create_user(db, "+34612345678")
        assert caller.id != guest_id
        assert not is_web_guest(caller)

    def test_a_typed_guest_phone_is_not_proven(self, client, db, restaurant):
        from app.services.phone_identity import phone_is_proven

        res = book(client, restaurant["id"])
        guest = db.get(User, db.get(Reservation, res.json()["id"]).user_id)
        assert not phone_is_proven(guest)


class TestWhereEmailsGo:
    def test_the_confirmation_goes_to_the_typed_email(
        self, client, restaurant, sent_emails
    ):
        book(client, restaurant["id"])
        assert [e["to_email"] for e in sent_emails] == ["ana@example.com"]
        assert sent_emails[0]["event"] == "reservation_confirmation"

    def test_the_confirmation_links_to_the_cancel_page(
        self, client, restaurant, sent_emails
    ):
        book(client, restaurant["id"])
        html = sent_emails[0]["html"]
        assert f"{settings.PUBLIC_URL}/cancel-booking#t=" in html
        assert read_guest_reservation_token(token_from_email(sent_emails[0]))

    def test_a_registered_diner_gets_no_cancel_link(
        self, client, restaurant, diner_headers, sent_emails
    ):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        assert res.status_code == 201
        assert all("/cancel-booking" not in e["html"] for e in sent_emails)

    def test_reserved_addresses_never_receive_email(self):
        guest = User(
            email=f"x@{GUEST_EMAIL_DOMAIN}", hashed_password=WEB_GUEST_PASSWORD
        )
        assert email_recipient(guest) is None
        guest.contact_email = "ana@example.com"
        assert email_recipient(guest) == "ana@example.com"
        ghost = User(
            email="abc@wa.placeholder.example.com", hashed_password="!whatsapp_ghost"
        )
        assert email_recipient(ghost) is None
        diner = User(email="pepe@example.com", hashed_password="x")
        assert email_recipient(diner) == "pepe@example.com"

    def test_a_contact_email_on_a_registered_account_is_ignored(self):
        diner = User(
            email="pepe@example.com",
            hashed_password="x",
            contact_email="other@example.com",
        )
        assert email_recipient(diner) == "pepe@example.com"


# ── The cancel link ──────────────────────────────────────────────────────────


@pytest.fixture()
def booked(client, restaurant, sent_emails):
    res = book(client, restaurant["id"])
    assert res.status_code == 201, res.text
    return {"id": res.json()["id"], "token": token_from_email(sent_emails[0])}


class TestLookup:
    def test_shows_the_booking(self, client, restaurant, booked):
        res = client.post("/reservations/guest/lookup", json={"token": booked["token"]})
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["id"] == booked["id"]
        assert body["restaurant_name"] == restaurant["name"]
        assert body["restaurant_slug"] == restaurant["slug"]
        assert body["status"] == "confirmed"
        assert body["guest_name"] == "Ana García"
        assert body["can_cancel"] is True
        assert "guest_phone" not in body and "guest_email" not in body

    @pytest.mark.parametrize("token", ["", "nonsense", "a.b.c"])
    def test_a_bad_token_is_404(self, client, token):
        res = client.post("/reservations/guest/lookup", json={"token": token})
        assert res.status_code == 404
        assert res.json()["detail"] == "Invalid or expired link"

    def test_a_session_token_is_not_a_link(self, client, db, booked):
        guest_id = db.get(Reservation, booked["id"]).user_id
        session = create_access_token(guest_id)
        res = client.post("/reservations/guest/lookup", json={"token": session})
        assert res.status_code == 404

    def test_a_token_signed_with_another_key_is_404(self, client, booked):
        forged = jwt.encode(
            {
                "sub": booked["id"],
                "type": "guest_reservation",
                "exp": datetime.now(timezone.utc) + timedelta(days=1),
            },
            "another-key",
            algorithm=settings.ALGORITHM,
        )
        res = client.post("/reservations/guest/lookup", json={"token": forged})
        assert res.status_code == 404

    def test_an_expired_token_is_404(self, client, booked):
        expired = jwt.encode(
            {
                "sub": booked["id"],
                "type": "guest_reservation",
                "exp": datetime.now(timezone.utc) - timedelta(seconds=1),
            },
            settings.SECRET_KEY,
            algorithm=settings.ALGORITHM,
        )
        res = client.post("/reservations/guest/lookup", json={"token": expired})
        assert res.status_code == 404

    def test_a_link_for_a_registered_diners_booking_is_404(
        self, client, db, restaurant, diner_headers
    ):
        res = client.post(
            "/reservations",
            json={
                "restaurant_id": restaurant["id"],
                "party_size": 2,
                "reservation_date": future_date(7),
                "reservation_start": "14:00",
            },
            headers=diner_headers,
        )
        reservation = db.get(Reservation, res.json()["id"])
        token = create_guest_reservation_token(reservation)
        assert (
            client.post("/reservations/guest/lookup", json={"token": token}).status_code
            == 404
        )
        assert (
            client.post("/reservations/guest/cancel", json={"token": token}).status_code
            == 404
        )
        assert db.get(Reservation, reservation.id).status == "confirmed"

    def test_the_link_is_never_a_session(self, client, booked):
        assert decode_token(booked["token"]) is None
        me = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {booked['token']}"}
        )
        assert me.status_code == 401

    def test_the_link_lasts_until_the_day_after_the_booking(self, db, booked):
        reservation = db.get(Reservation, booked["id"])
        claims = jwt.get_unverified_claims(booked["token"])
        expires = datetime.fromtimestamp(claims["exp"], tz=timezone.utc).date()
        assert expires == reservation.reservation_date + timedelta(days=2)


class TestCancel:
    def test_cancels_the_booking(self, client, db, booked, sent_emails):
        res = client.post("/reservations/guest/cancel", json={"token": booked["token"]})
        assert res.status_code == 200, res.text
        assert res.json()["status"] == "cancelled"
        assert res.json()["can_cancel"] is False
        db.expire_all()
        assert db.get(Reservation, booked["id"]).status == "cancelled"
        cancellation = [
            e for e in sent_emails if e["event"] == "reservation_cancellation"
        ]
        assert [e["to_email"] for e in cancellation] == ["ana@example.com"]

    def test_cancelling_twice_is_fine(self, client, booked, sent_emails):
        client.post("/reservations/guest/cancel", json={"token": booked["token"]})
        res = client.post("/reservations/guest/cancel", json={"token": booked["token"]})
        assert res.status_code == 200
        assert res.json()["status"] == "cancelled"
        cancellation = [
            e for e in sent_emails if e["event"] == "reservation_cancellation"
        ]
        assert len(cancellation) == 1

    def test_a_bad_token_cancels_nothing(self, client, db, booked):
        res = client.post("/reservations/guest/cancel", json={"token": "nonsense"})
        assert res.status_code == 404
        assert db.get(Reservation, booked["id"]).status == "confirmed"

    @pytest.mark.parametrize("final", ["completed", "no_show"])
    def test_a_finished_booking_cannot_be_cancelled(self, client, db, booked, final):
        reservation = db.get(Reservation, booked["id"])
        reservation.status = final
        db.commit()
        lookup = client.post(
            "/reservations/guest/lookup", json={"token": booked["token"]}
        )
        assert lookup.json()["can_cancel"] is False
        res = client.post("/reservations/guest/cancel", json={"token": booked["token"]})
        assert res.status_code == 409
        assert "call the restaurant" in res.json()["detail"]
        db.expire_all()
        assert db.get(Reservation, booked["id"]).status == final

    def test_a_booking_that_has_started_cannot_be_cancelled(
        self, client, db, restaurant, sent_emails, madrid_clock
    ):
        # Madrid's day, not the machine's: between midnight in Madrid and in UTC
        # date.today() is yesterday there, and the booking was refused as past.
        day = madrid_clock("12:00").date()
        res = book(
            client,
            restaurant["id"],
            reservation_date=day.isoformat(),
            reservation_start="14:00",
        )
        assert res.status_code == 201, res.text
        token = token_from_email(sent_emails[0])
        assert (
            client.post("/reservations/guest/lookup", json={"token": token}).json()[
                "can_cancel"
            ]
            is True
        )

        madrid_clock("14:05", day)
        assert (
            client.post("/reservations/guest/lookup", json={"token": token}).json()[
                "can_cancel"
            ]
            is False
        )
        res = client.post("/reservations/guest/cancel", json={"token": token})
        assert res.status_code == 409
        db.expire_all()
        assert (
            db.get(Reservation, token and read_guest_reservation_token(token)).status
            == "confirmed"
        )


class TestReviewFollowUps:
    def test_forgot_password_never_writes_to_a_guest_placeholder(
        self, client, db, restaurant, monkeypatch
    ):
        import app.routers.auth as auth_router

        sent = []
        monkeypatch.setattr(
            auth_router, "email_password_reset", lambda *a, **k: sent.append(a)
        )
        res = book(client, restaurant["id"])
        guest = db.get(User, db.get(Reservation, res.json()["id"]).user_id)

        reply = client.post("/auth/forgot-password", json={"email": guest.email})

        assert reply.status_code == 200
        assert sent == []
        db.refresh(guest)
        assert is_web_guest(guest)

    def test_forgot_password_still_works_for_accounts(
        self, client, diner_token, monkeypatch
    ):
        import app.routers.auth as auth_router

        sent = []
        monkeypatch.setattr(
            auth_router, "email_password_reset", lambda *a, **k: sent.append(a)
        )
        me = client.get(
            "/auth/me", headers={"Authorization": f"Bearer {diner_token}"}
        ).json()
        client.post("/auth/forgot-password", json={"email": me["email"]})
        assert [a[0] for a in sent] == [me["email"]]

    def test_staff_see_and_find_the_email_the_guest_typed(
        self, client, restaurant, owner_headers
    ):
        book(client, restaurant["id"])

        listed = client.get(
            f"/restaurants/{restaurant['id']}/guests", headers=owner_headers
        )
        assert listed.status_code == 200, listed.text
        emails = [g["email"] for g in listed.json()["items"]]
        assert emails == ["ana@example.com"]

        found = client.get(
            f"/restaurants/{restaurant['id']}/guests",
            params={"search": "ana@example"},
            headers=owner_headers,
        )
        assert [g["full_name"] for g in found.json()["items"]] == ["Ana García"]
