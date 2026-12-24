import logging
from concurrent.futures import ThreadPoolExecutor

from app.models.schemas.analytics import PublicStatsOut
from app.models.schemas.common import PaginatedResponse
from app.models.schemas.property import PropertyCard, PropertySearchQuery
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.firestore_client import get_firestore_client
from app.services.cache_service import CacheService
from app.services.property_service import PropertyService
from app.services.public_data import get_cached_colleges

logger = logging.getLogger(__name__)

_cache = CacheService()
_analytics_repo = AnalyticsRepository()
_property_service = PropertyService()


def _load_public_stats_dict() -> dict:
    return _analytics_repo.get_public_stats().model_dump()


def _stats_valid(data: dict) -> bool:
    return bool(
        isinstance(data, dict)
        and (
            data.get("colleges_covered", 0) > 0
            or data.get("verified_listings", 0) > 0
            or data.get("students_active", 0) > 0
        )
    )


def get_cached_public_stats() -> PublicStatsOut:
    """Return public stats via Stale-While-Revalidate caching (5m fresh, 24h stale fallback)."""
    data = _cache.get_swr(
        "cache:public:stats",
        _load_public_stats_dict,
        fresh_ttl=300,
        stale_ttl=86400,
        cache_if=_stats_valid,
    )
    return PublicStatsOut(**data)


def get_cached_search(query: PropertySearchQuery) -> PaginatedResponse[PropertyCard]:
    """Return search results computed from the cached live listings."""
    items, total = _property_service.search(query)
    return PaginatedResponse[PropertyCard](items=items, page=query.page, limit=query.limit, total=total)


def warm_public_caches() -> dict:
    """Pre-warm Firestore client and high-traffic public caches in parallel."""
    get_firestore_client()
    results = {"stats": False, "colleges": False, "search": False}

    def _warm_stats() -> bool:
        get_cached_public_stats()
        return True

    def _warm_colleges() -> bool:
        get_cached_colleges()
        return True

    def _warm_default_searches() -> bool:
        get_cached_search(PropertySearchQuery(sort="newest", page=1, limit=20))
        return True

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {
            "stats": pool.submit(_warm_stats),
            "colleges": pool.submit(_warm_colleges),
            "search": pool.submit(_warm_default_searches),
        }
        for key, fut in futs.items():
            try:
                results[key] = fut.result()
            except Exception as exc:
                logger.warning("[Warmup] Failed to warm %s: %s", key, exc)

    return results
