"""Shared cached reads for public pages, so Firestore cost does not depend on visitor traffic."""

from typing import List

from app.models.schemas.college import CollegeOut
from app.models.schemas.property import PropertyCard
from app.repositories.college_repository import CollegeRepository
from app.repositories.property_repository import PropertyRepository
from app.services.cache_service import CacheService

_cache = CacheService()
_college_repo = CollegeRepository()
_property_repo = PropertyRepository()


def get_cached_colleges() -> List[CollegeOut]:
    """Return active colleges via Stale-While-Revalidate caching (1h fresh, 7d stale fallback)."""
    cached = _cache.get_swr(
        "cache:colleges:all",
        lambda: [item.model_dump() for item in _college_repo.list_active()],
        fresh_ttl=3600,
        stale_ttl=604800,
        cache_if=lambda items: isinstance(items, list) and len(items) > 0,
    )
    return [CollegeOut(**c) for c in cached]


def get_cached_live_listings() -> List[PropertyCard]:
    """Return every live listing (5m fresh, 1h stale). Cleared by the "cache:search:*" invalidations."""
    cached = _cache.get_swr(
        "cache:search:live",
        lambda: [item.model_dump() for item in _property_repo.search_all_live()],
        fresh_ttl=300,
        stale_ttl=3600,
    )
    return [PropertyCard(**p) for p in cached]
