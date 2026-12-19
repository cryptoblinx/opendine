"""Hiring a worker in tests, the way the product does it."""

from app.core.security import create_access_token


def hire(
    client,
    owner_headers: dict,
    restaurant_id: str,
    *,
    email: str,
    full_name: str,
    role: str = "staff",
) -> tuple[str, dict]:
    """The owner adds a new worker through the staff form, which makes the account.

    The form refuses an email that already has an account
    ("new email only"), so tests can no longer sign the worker up first. Returns
    the membership id and the worker's Bearer headers, as their own login would
    give them (a new account's token_version is 0).
    """
    added = client.post(
        f"/restaurants/{restaurant_id}/staff",
        json={"email": email, "full_name": full_name, "role": role},
        headers=owner_headers,
    )
    assert added.status_code == 201, added.text
    token = create_access_token(added.json()["user_id"], token_version=0)
    return added.json()["id"], {"Authorization": f"Bearer {token}"}
