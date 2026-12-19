"""
Create the first platform_admin user.

Usage:
    python bin/seed_admin.py

Reads credentials from env vars (or prompts interactively):
    ADMIN_EMAIL    — required
    ADMIN_PASSWORD — required (must meet password policy)
    ADMIN_NAME     — optional (default: "Platform Admin")
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def main() -> None:
    email = os.environ.get("ADMIN_EMAIL") or input("Admin email: ").strip()
    password = os.environ.get("ADMIN_PASSWORD") or input("Admin password: ").strip()
    full_name = os.environ.get("ADMIN_NAME", "Platform Admin")

    if not email or not password:
        print("ERROR: email and password are required", file=sys.stderr)
        sys.exit(1)

    if len(password) < 8:
        print("ERROR: password must be at least 8 characters", file=sys.stderr)
        sys.exit(1)

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            if existing.role == "platform_admin":
                print(f"Platform admin already exists: {email}")
                sys.exit(0)
            else:
                existing.role = "platform_admin"
                db.commit()
                print(f"Promoted existing user to platform_admin: {email}")
                return

        admin = User(
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            role="platform_admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print(f"Created platform_admin: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
