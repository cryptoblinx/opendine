"""
Group service — computes cross-restaurant availability for a hospitality group.
"""

from __future__ import annotations

import logging
from datetime import date

from sqlalchemy.orm import Session

from app.models.restaurant import Restaurant
from app.schemas.group import GroupAlternative
from app.services.availability import compute_availability

logger = logging.getLogger(__name__)


def get_group_alternatives(
    db: Session,
    source_restaurant: Restaurant,
    group_id: str,
    req_date: date,
    party_size: int,
) -> list[GroupAlternative]:
    """
    Return GroupAlternative objects for all active siblings in the group
    that have at least one available slot on req_date for party_size.

    The source_restaurant itself is excluded.
    Errors in computing a sibling's availability are logged and skipped.
    """
    siblings = (
        db.query(Restaurant)
        .filter(
            Restaurant.group_id == group_id,
            Restaurant.id != source_restaurant.id,
            Restaurant.is_active.is_(True),
            Restaurant.approval_status == "approved",
        )
        .all()
    )

    alternatives: list[GroupAlternative] = []
    for sibling in siblings:
        try:
            # Only the sibling's own slots: asking it for the group's
            # alternatives too made the venues call each other without end.
            avail = compute_availability(
                db, sibling, req_date, party_size, include_group_alternatives=False
            )
            available_slots = [s.time for s in avail.slots if s.available]
            if not available_slots:
                continue
            alternatives.append(
                GroupAlternative(
                    restaurant_id=sibling.id,
                    restaurant_name=sibling.name,
                    restaurant_slug=sibling.slug,
                    address=f"{sibling.address}, {sibling.city}",
                    cover_image_url=sibling.cover_image_url,
                    available_slots=available_slots,
                    next_available=available_slots[0],
                )
            )
        except Exception:
            logger.warning(
                "Failed to compute availability for sibling %s in group %s",
                sibling.id,
                group_id,
                exc_info=True,
            )

    return alternatives


def get_group_siblings_context(
    db: Session,
    restaurant: Restaurant,
) -> list[dict]:
    """
    Return minimal sibling info for WhatsApp concierge system prompt injection.
    Returns [] if restaurant has no group.
    """
    if not restaurant.group_id:
        return []
    siblings = (
        db.query(Restaurant)
        .filter(
            Restaurant.group_id == restaurant.group_id,
            Restaurant.id != restaurant.id,
            Restaurant.is_active.is_(True),
            Restaurant.approval_status == "approved",
        )
        .all()
    )
    return [
        {
            "name": s.name,
            "address": f"{s.address}, {s.city}",
            "slug": s.slug,
        }
        for s in siblings
    ]
