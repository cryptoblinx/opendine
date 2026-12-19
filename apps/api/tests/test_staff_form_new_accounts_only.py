"""The staff form makes new accounts; it never takes over someone else's.

A review found that adding an email that already had an account overwrote its name and phone and switched a deactivated login
back on, for any account. The first design was "keep their details"; the review
showed an owner could still add a diner and then rename them (a phone changed to
the owner's WhatsApp number lets the concierge act as that diner), and could
read anyone's name and phone by typing their email. The decision: "new email only". An email that already has an account is refused unless
the person is already on this restaurant's team.
"""

from datetime import datetime, timezone

from sqlalchemy import event

from app.core.security import hash_password
from app.models.restaurant import RestaurantStaff
from app.models.user import User

REFUSED = "This email cannot be added to the team. Use another one."
NEW = {
    "email": "camarera.nueva@example.com",
    "full_name": "Camarera Nueva",
    "phone": "699000111",
    "role": "staff",
}
SECOND_BAR = {
    "name": "Otro Bar",
    "cuisine_type": "spanish",
    "price_range": 2,
    "address": "Calle Otra 2",
    "city": "Valencia",
    "postal_code": "46002",
    "tax_id": "B76543214",
}


def _add(client, headers, restaurant_id, body):
    return client.post(
        f"/restaurants/{restaurant_id}/staff", json=body, headers=headers
    )


def _edit(client, headers, restaurant_id, staff_id, body):
    return client.patch(
        f"/restaurants/{restaurant_id}/staff/{staff_id}", json=body, headers=headers
    )


def _user(db, email: str) -> User:
    user = db.query(User).filter(User.email == email).one()
    db.refresh(user)
    return user


def _second_bar(client) -> str:
    signup = client.post(
        "/auth/register",
        json={
            "email": "otra.duena@example.com",
            "password": "TestPass123!",
            "full_name": "Otra Dueña",
            "role": "restaurant_admin",
        },
    )
    assert signup.status_code == 201, signup.text
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    bar = client.post("/restaurants", json=SECOND_BAR, headers=headers)
    assert bar.status_code == 201, bar.text
    return bar.json()["id"]


def test_an_email_with_an_account_is_refused_and_the_account_left_alone(
    client, db, diner_headers, owner_headers, restaurant
):
    res = _add(
        client, owner_headers, restaurant["id"], {**NEW, "email": "diner@example.com"}
    )

    # Nothing about the account comes back: not its name, phone or role.
    assert (res.status_code, res.json()) == (409, {"detail": REFUSED})
    diner = _user(db, "diner@example.com")
    assert (diner.full_name, diner.phone, diner.role, diner.is_active) == (
        "Test Diner",
        None,
        "diner",
        True,
    )
    assert db.query(RestaurantStaff).filter_by(user_id=diner.id).count() == 0


def test_the_email_check_ignores_capitals(client, db, owner_headers, restaurant):
    # /auth/register keeps the capitals before the @.
    signup = client.post(
        "/auth/register",
        json={
            "email": "Diner.Mixed@example.com",
            "password": "TestPass123!",
            "full_name": "Mixed Case",
            "role": "diner",
        },
    )
    assert signup.status_code == 201, signup.text
    res = _add(
        client,
        owner_headers,
        restaurant["id"],
        {**NEW, "email": "diner.mixed@example.com"},
    )
    assert res.status_code == 409
    assert db.query(User).filter(User.full_name == "Camarera Nueva").count() == 0


def test_another_restaurants_owner_is_refused(client, owner_headers, restaurant):
    _second_bar(client)
    res = _add(
        client,
        owner_headers,
        restaurant["id"],
        {**NEW, "email": "otra.duena@example.com"},
    )
    assert (res.status_code, res.json()) == (409, {"detail": REFUSED})


def test_a_new_email_makes_an_account_with_the_typed_details(
    client, db, owner_headers, restaurant
):
    res = _add(
        client,
        owner_headers,
        restaurant["id"],
        {**NEW, "full_name": "  Camarera Nueva  "},
    )
    assert res.status_code == 201, res.text
    user = _user(db, "camarera.nueva@example.com")
    assert (user.full_name, user.phone, user.role) == (
        "Camarera Nueva",
        "699000111",
        "restaurant_staff",
    )


def test_someone_already_on_the_team_can_be_added_back(
    client, db, owner_headers, restaurant
):
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    removed = client.delete(
        f"/restaurants/{restaurant['id']}/staff/{staff_id}", headers=owner_headers
    )
    assert removed.status_code in (200, 204), removed.text

    res = _add(
        client,
        owner_headers,
        restaurant["id"],
        {**NEW, "full_name": "Otro Nombre", "role": "host"},
    )
    assert res.status_code == 201, res.text
    assert (res.json()["id"], res.json()["is_active"], res.json()["role"]) == (
        staff_id,
        True,
        "host",
    )
    # Adding back changes the membership, never the account.
    assert _user(db, "camarera.nueva@example.com").full_name == "Camarera Nueva"


def test_a_switched_off_account_is_not_switched_back_on(
    client, db, owner_headers, restaurant
):
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    client.delete(
        f"/restaurants/{restaurant['id']}/staff/{staff_id}", headers=owner_headers
    )
    user = _user(db, "camarera.nueva@example.com")
    user.is_active = False
    db.commit()

    assert _add(client, owner_headers, restaurant["id"], NEW).status_code == 409
    assert _user(db, "camarera.nueva@example.com").is_active is False


def test_the_restaurant_keeps_its_own_staff_accounts_up_to_date(
    client, db, owner_headers, restaurant
):
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    res = _edit(
        client,
        owner_headers,
        restaurant["id"],
        staff_id,
        {"full_name": "Nombre Corregido", "phone": "611222333"},
    )
    assert res.status_code == 200, res.text
    user = _user(db, "camarera.nueva@example.com")
    assert (user.full_name, user.phone) == ("Nombre Corregido", "611222333")


def _shared_with_another_bar(
    client, db, owner_headers, restaurant, *, active_there: bool
):
    """A worker another restaurant also employed. The API can't make this any more;
    older data can have it, so the row is written directly."""
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    user = _user(db, "camarera.nueva@example.com")
    db.add(
        RestaurantStaff(
            restaurant_id=_second_bar(client),
            user_id=user.id,
            role="staff",
            is_active=active_there,
        )
    )
    db.commit()
    return staff_id


def test_a_worker_another_restaurant_employs_is_not_renamed(
    client, db, owner_headers, restaurant
):
    staff_id = _shared_with_another_bar(
        client, db, owner_headers, restaurant, active_there=True
    )
    res = _edit(
        client, owner_headers, restaurant["id"], staff_id, {"full_name": "Otro Nombre"}
    )
    assert res.status_code == 409, res.text
    assert _user(db, "camarera.nueva@example.com").full_name == "Camarera Nueva"


def test_a_worker_another_restaurant_only_switched_off_is_not_renamed_either(
    client, db, owner_headers, restaurant
):
    staff_id = _shared_with_another_bar(
        client, db, owner_headers, restaurant, active_there=False
    )
    res = _edit(
        client, owner_headers, restaurant["id"], staff_id, {"phone": "611000000"}
    )
    assert res.status_code == 409, res.text


def test_a_role_change_goes_through_with_the_details_sent_back_unchanged(
    client, db, owner_headers, restaurant
):
    # The web form sends the stored name and phone back on every save ("" for no
    # phone). Stored spaces must not look like a change and block the role.
    staff_id = _shared_with_another_bar(
        client, db, owner_headers, restaurant, active_there=True
    )
    user = _user(db, "camarera.nueva@example.com")
    user.full_name, user.phone = "Camarera Nueva ", None
    db.commit()

    res = _edit(
        client,
        owner_headers,
        restaurant["id"],
        staff_id,
        {"full_name": "Camarera Nueva ", "phone": "", "role": "host"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["role"] == "host"


def test_blank_names_are_refused(client, owner_headers, restaurant):
    assert (
        _add(
            client, owner_headers, restaurant["id"], {**NEW, "full_name": "   "}
        ).status_code
        == 422
    )


def test_a_login_made_by_the_staff_form_works_once_the_worker_sets_a_password(
    client, db, owner_headers, restaurant
):
    # How a new worker gets in: "¿Olvidaste tu contraseña?" sets the password.
    _add(client, owner_headers, restaurant["id"], NEW)
    user = _user(db, "camarera.nueva@example.com")
    user.hashed_password = hash_password("WorkerPass1!")
    db.commit()
    login = client.post(
        "/auth/login", json={"email": NEW["email"], "password": "WorkerPass1!"}
    )
    assert login.status_code == 200, login.text


def test_an_older_link_to_someones_own_account_is_not_renamed(
    client, db, diner_headers, owner_headers, restaurant
):
    # The old form linked existing accounts; such a row can still exist. The
    # account is the diner's own, so this restaurant can't rename it.
    diner = _user(db, "diner@example.com")
    row = RestaurantStaff(
        restaurant_id=restaurant["id"], user_id=diner.id, role="staff"
    )
    db.add(row)
    db.commit()

    res = _edit(
        client, owner_headers, restaurant["id"], row.id, {"full_name": "Otro Nombre"}
    )
    assert res.status_code == 409, res.text
    assert _user(db, "diner@example.com").full_name == "Test Diner"


def test_a_role_change_never_turns_someones_own_account_into_staff(
    client, db, diner_headers, owner_headers, restaurant
):
    # An old-form link (or one an admin set back to diner): saving the web form,
    # which always sends the role and status, used to make the account staff
    # again, and so renamable on the next save.
    diner = _user(db, "diner@example.com")
    row = RestaurantStaff(
        restaurant_id=restaurant["id"], user_id=diner.id, role="staff"
    )
    db.add(row)
    db.commit()

    res = _edit(
        client,
        owner_headers,
        restaurant["id"],
        row.id,
        {"full_name": "Test Diner", "phone": "", "role": "host", "is_active": True},
    )
    assert res.status_code == 200, res.text
    assert _user(db, "diner@example.com").role == "diner"
    renamed = _edit(
        client, owner_headers, restaurant["id"], row.id, {"full_name": "Otro"}
    )
    assert renamed.status_code == 409


def test_an_account_the_old_form_captured_is_not_renamed(
    client, db, diner_headers, owner_headers, restaurant
):
    # What the old form really left behind: a diner's own account, made long
    # before, turned into staff and linked here alone. Only an account the staff
    # form made for this restaurant (in the same request as its job) is renamable.
    diner = _user(db, "diner@example.com")
    diner.role = "restaurant_staff"
    diner.created_at = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    row = RestaurantStaff(
        restaurant_id=restaurant["id"], user_id=diner.id, role="staff"
    )
    db.add(row)
    db.commit()

    res = _edit(client, owner_headers, restaurant["id"], row.id, {"phone": "611000999"})
    assert res.status_code == 409, res.text
    assert _user(db, "diner@example.com").phone is None


def test_adding_someone_back_leaves_their_whole_account_alone(
    client, db, owner_headers, restaurant
):
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    client.delete(
        f"/restaurants/{restaurant['id']}/staff/{staff_id}", headers=owner_headers
    )

    # Same role, different name and phone typed: only the job comes back.
    again = {**NEW, "full_name": "Otro Nombre", "phone": "611111111"}
    res = _add(client, owner_headers, restaurant["id"], again)
    assert res.status_code == 201, res.text
    user = _user(db, "camarera.nueva@example.com")
    assert (user.full_name, user.phone, user.is_active) == (
        "Camarera Nueva",
        "699000111",
        True,
    )


def test_an_owner_the_old_form_linked_is_not_renamed(
    client, db, owner_headers, restaurant
):
    _second_bar(client)
    owner = _user(db, "otra.duena@example.com")
    row = RestaurantStaff(
        restaurant_id=restaurant["id"], user_id=owner.id, role="staff"
    )
    db.add(row)
    db.commit()

    res = _edit(
        client, owner_headers, restaurant["id"], row.id, {"full_name": "Robada"}
    )
    assert res.status_code == 409, res.text
    assert _user(db, "otra.duena@example.com").full_name == "Otra Dueña"


def test_capitals_typed_in_the_form_still_find_the_account(
    client, db, diner_headers, owner_headers, restaurant
):
    typed = {**NEW, "email": "DINER@Example.com"}
    assert _add(client, owner_headers, restaurant["id"], typed).status_code == 409
    assert _user(db, "diner@example.com").role == "diner"


def test_a_blank_name_is_refused_on_the_edit_form_too(
    client, owner_headers, restaurant
):
    staff_id = _add(client, owner_headers, restaurant["id"], NEW).json()["id"]
    res = _edit(client, owner_headers, restaurant["id"], staff_id, {"full_name": "   "})
    assert res.status_code == 422


def test_an_empty_stored_phone_sent_back_empty_is_no_change(
    client, db, owner_headers, restaurant
):
    # The old edit form saved "" for no phone; the web still sends "" back.
    staff_id = _shared_with_another_bar(
        client, db, owner_headers, restaurant, active_there=True
    )
    user = _user(db, "camarera.nueva@example.com")
    user.phone = ""
    db.commit()

    res = _edit(
        client,
        owner_headers,
        restaurant["id"],
        staff_id,
        {"full_name": "Camarera Nueva", "phone": "", "role": "runner"},
    )
    assert res.status_code == 200, res.text


def test_adding_back_finds_the_team_account_past_a_case_twin(
    client, db, owner_headers, restaurant
):
    # /auth/register keeps capitals, so "Ana.Worker@" and "ana.worker@" can be two
    # accounts. Adding back must pick the one on this team, whichever comes first.
    twin = client.post(
        "/auth/register",
        json={
            "email": "Ana.Worker@example.com",
            "password": "TestPass123!",
            "full_name": "Otra Ana",
            "role": "diner",
        },
    )
    assert twin.status_code == 201, twin.text
    worker = User(
        email="ana.worker@example.com",
        hashed_password=hash_password("WorkerPass1!"),
        full_name="Ana Camarera",
        role="restaurant_staff",
    )
    db.add(worker)
    db.flush()
    row = RestaurantStaff(
        restaurant_id=restaurant["id"], user_id=worker.id, role="staff", is_active=False
    )
    db.add(row)
    db.commit()

    res = _add(
        client,
        owner_headers,
        restaurant["id"],
        {**NEW, "email": "ana.worker@example.com"},
    )
    assert res.status_code == 201, res.text
    assert (res.json()["id"], res.json()["is_active"]) == (row.id, True)


def test_an_account_made_while_the_form_was_saving_is_refused_not_a_500(
    client, db, owner_headers, restaurant
):
    # Two restaurants add one new email at the same instant. Both look the email
    # up and find nothing; the first one's account is saved before the second's,
    # so the second's hits the unique email. That second one used to get a 500.
    # Simulated: the other account is written right after this request's lookup.
    email = "camarera.doble@example.com"
    written = []

    def other_request_saves_first(state):
        if written or not state.is_select or "lower(" not in str(state.statement):
            return None
        found = state.invoke_statement().freeze()
        db.connection().execute(
            User.__table__.insert().values(
                email=email,
                hashed_password=hash_password("OtherPass1!"),
                full_name="Otra Persona",
                role="restaurant_staff",
            )
        )
        written.append(True)
        return found()

    event.listen(db, "do_orm_execute", other_request_saves_first)
    try:
        res = _add(client, owner_headers, restaurant["id"], {**NEW, "email": email})
    finally:
        event.remove(db, "do_orm_execute", other_request_saves_first)

    assert written, "the lookup never ran"
    assert (res.status_code, res.json()["detail"]) == (409, REFUSED)
    other = _user(db, email)
    assert other.full_name == "Otra Persona"
    assert (
        db.query(RestaurantStaff)
        .filter(
            RestaurantStaff.restaurant_id == restaurant["id"],
            RestaurantStaff.user_id == other.id,
        )
        .count()
        == 0
    )
    # Only the refused account was undone; the next save works.
    assert _add(client, owner_headers, restaurant["id"], NEW).status_code == 201


def test_a_whatsapp_placeholder_email_is_refused(client, db, owner_headers, restaurant):
    # A number's placeholder email is computable; an account holding it first
    # would make the concierge fail for that number.
    email = "0123456789abcdef@wa.placeholder.example.com"

    res = _add(client, owner_headers, restaurant["id"], {**NEW, "email": email})

    assert (res.status_code, res.json()) == (409, {"detail": REFUSED})
    assert db.query(User).filter(User.email == email).first() is None
