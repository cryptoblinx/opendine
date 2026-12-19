"""Public discovery endpoint — no auth required."""

from fastapi import APIRouter

from app.deps import DbSession
from app.schemas.discovery import DiscoveryRestaurantResponse
from app.services import discovery_service

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.get("", response_model=list[DiscoveryRestaurantResponse])
def get_discovery(
    db: DbSession,
    city: str | None = None,
    neighborhood: str | None = None,
):
    """Public: return all takeaway restaurants with an active menu today."""
    return discovery_service.get_discovery(db, city=city, neighborhood=neighborhood)
