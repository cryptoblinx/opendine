"""
Tests for auth endpoints: register, login, me, and password reset.
"""

from app.models.user import User
from app.routers.auth import _create_reset_token


VALID_USER = {
    "email": "user@example.com",
    "password": "StrongPass1!",
    "full_name": "Jane Doe",
    "role": "diner",
}


class TestRegister:
    def test_register_success(self, client):
        res = client.post("/auth/register", json=VALID_USER)
        assert res.status_code == 201
        body = res.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"
        assert body["user"]["email"] == VALID_USER["email"]
        assert body["user"]["full_name"] == VALID_USER["full_name"]
        assert body["user"]["role"] == "diner"
        assert "password" not in body["user"]
        assert "hashed_password" not in body["user"]

    def test_register_restaurant_admin(self, client):
        payload = {
            **VALID_USER,
            "email": "admin@example.com",
            "role": "restaurant_admin",
        }
        res = client.post("/auth/register", json=payload)
        assert res.status_code == 201
        assert res.json()["user"]["role"] == "restaurant_admin"

    def test_owner_signup_is_closed_when_the_switch_is_off(self, client, monkeypatch):
        # Restaurants can be onboarded by hand instead of through self-signup.
        from app.core.config import settings

        monkeypatch.setattr(settings, "OWNER_SELF_SIGNUP_ENABLED", False)
        payload = {
            **VALID_USER,
            "email": "owner-closed@example.com",
            "role": "restaurant_admin",
        }
        res = client.post("/auth/register", json=payload)
        assert res.status_code == 403
        assert "disabled" in res.json()["detail"]
        assert (
            client.post(
                "/auth/login",
                json={"email": payload["email"], "password": payload["password"]},
            ).status_code
            == 401
        )

    def test_diners_still_sign_up_when_the_owner_switch_is_off(
        self, client, monkeypatch
    ):
        from app.core.config import settings

        monkeypatch.setattr(settings, "OWNER_SELF_SIGNUP_ENABLED", False)
        res = client.post(
            "/auth/register", json={**VALID_USER, "email": "diner-open@example.com"}
        )
        assert res.status_code == 201
        assert res.json()["user"]["role"] == "diner"

    def test_owner_signup_is_on_by_default(self):
        from app.core.config import Settings

        assert Settings.model_fields["OWNER_SELF_SIGNUP_ENABLED"].default is True

    def test_register_duplicate_email_returns_409(self, client):
        client.post("/auth/register", json=VALID_USER)
        res = client.post("/auth/register", json=VALID_USER)
        assert res.status_code == 409
        assert "already registered" in res.json()["detail"].lower()

    def test_register_short_password_returns_422(self, client):
        payload = {**VALID_USER, "password": "short"}
        res = client.post("/auth/register", json=payload)
        assert res.status_code == 422

    def test_register_invalid_email_returns_422(self, client):
        payload = {**VALID_USER, "email": "not-an-email"}
        res = client.post("/auth/register", json=payload)
        assert res.status_code == 422

    def test_register_missing_fields_returns_422(self, client):
        res = client.post("/auth/register", json={"email": "x@example.com"})
        assert res.status_code == 422


class TestLogin:
    def test_login_success(self, client):
        client.post("/auth/register", json=VALID_USER)
        res = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": VALID_USER["password"]},
        )
        assert res.status_code == 200
        body = res.json()
        assert "access_token" in body
        assert body["user"]["email"] == VALID_USER["email"]

    def test_login_wrong_password_returns_401(self, client):
        client.post("/auth/register", json=VALID_USER)
        res = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": "wrongpassword"},
        )
        assert res.status_code == 401

    def test_login_unknown_email_returns_401(self, client):
        res = client.post(
            "/auth/login",
            json={"email": "nobody@example.com", "password": "anything"},
        )
        assert res.status_code == 401

    def test_login_of_a_switched_off_account_says_so(self, client, db):
        # The web shows its own words for this answer by matching this detail
        # (apps/web/src/lib/loginError.ts): change both together.
        client.post("/auth/register", json=VALID_USER)
        user = db.query(User).filter(User.email == VALID_USER["email"]).one()
        user.is_active = False
        db.commit()
        res = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": VALID_USER["password"]},
        )
        assert (res.status_code, res.json()["detail"]) == (403, "Account is inactive")

    def test_login_returns_valid_token(self, client):
        client.post("/auth/register", json=VALID_USER)
        login_res = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": VALID_USER["password"]},
        )
        token = login_res.json()["access_token"]
        me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_res.status_code == 200
        assert me_res.json()["email"] == VALID_USER["email"]


class TestGetMe:
    def test_get_me_returns_current_user(self, client, diner_headers):
        res = client.get("/auth/me", headers=diner_headers)
        assert res.status_code == 200
        body = res.json()
        assert body["email"] == "diner@example.com"
        assert body["full_name"] == "Test Diner"
        assert "id" in body
        assert "created_at" in body

    def test_get_me_unauthenticated_returns_4xx(self, client):
        res = client.get("/auth/me")
        assert res.status_code in (401, 403)

    def test_get_me_invalid_token_returns_4xx(self, client):
        res = client.get(
            "/auth/me", headers={"Authorization": "Bearer invalid.token.here"}
        )
        assert res.status_code in (401, 403)


class TestUpdateMe:
    def test_update_full_name(self, client, diner_headers):
        res = client.patch(
            "/auth/me",
            json={"full_name": "Updated Name"},
            headers=diner_headers,
        )
        assert res.status_code == 200
        assert res.json()["full_name"] == "Updated Name"

    def test_update_phone(self, client, diner_headers):
        res = client.patch(
            "/auth/me",
            json={"phone": "+34 612 345 678"},
            headers=diner_headers,
        )
        assert res.status_code == 200
        assert res.json()["phone"] == "+34612345678"

    def test_update_push_token(self, client, diner_headers):
        res = client.patch(
            "/auth/me",
            json={"expo_push_token": "ExponentPushToken[test-device-token]"},
            headers=diner_headers,
        )
        assert res.status_code == 200


class TestPasswordReset:
    def test_forgot_password_always_returns_200(self, client):
        client.post("/auth/register", json=VALID_USER)
        res = client.post("/auth/forgot-password", json={"email": VALID_USER["email"]})
        assert res.status_code == 200
        assert "reset link" in res.json()["message"].lower()

    def test_reset_password_with_valid_token(self, client):
        register_res = client.post("/auth/register", json=VALID_USER)
        assert register_res.status_code == 201
        user_id = register_res.json()["user"]["id"]
        token = _create_reset_token(user_id, token_version=0)

        reset_res = client.post(
            "/auth/reset-password",
            json={"token": token, "new_password": "NewStrongPass1!"},
        )
        assert reset_res.status_code == 200

        old_login = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": VALID_USER["password"]},
        )
        assert old_login.status_code == 401

        new_login = client.post(
            "/auth/login",
            json={"email": VALID_USER["email"], "password": "NewStrongPass1!"},
        )
        assert new_login.status_code == 200

    def test_reset_password_with_invalid_token(self, client):
        res = client.post(
            "/auth/reset-password",
            json={"token": "bad-token", "new_password": "NewStrongPass1!"},
        )
        assert res.status_code == 400
