"""
Create an API key for the agent API (/api/v1/...) and the MCP server.

Usage:
    python bin/create_agent_key.py [--label NAME] [--restaurant-slug SLUG]

The key is printed once. Only its SHA-256 hash is stored, so keep the printed
value somewhere safe. With --restaurant-slug the key can only book at that
restaurant; without it the key works for every restaurant.
"""

import argparse
import hashlib
import os
import secrets
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.core.database import SessionLocal
from app.models.agent_api_key import AgentApiKey
from app.models.restaurant import Restaurant


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an agent API key")
    parser.add_argument("--label", default="agent", help="name shown for the key")
    parser.add_argument(
        "--restaurant-slug", default=None, help="limit the key to one restaurant"
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        restaurant_id = None
        if args.restaurant_slug:
            restaurant = (
                db.query(Restaurant)
                .filter(Restaurant.slug == args.restaurant_slug)
                .first()
            )
            if restaurant is None:
                print(
                    f"ERROR: no restaurant with slug {args.restaurant_slug!r}",
                    file=sys.stderr,
                )
                sys.exit(1)
            restaurant_id = restaurant.id

        key = "od_" + secrets.token_urlsafe(32)
        db.add(
            AgentApiKey(
                key_hash=hashlib.sha256(key.encode()).hexdigest(),
                label=args.label,
                restaurant_id=restaurant_id,
            )
        )
        db.commit()
    finally:
        db.close()

    print(key)


if __name__ == "__main__":
    main()
