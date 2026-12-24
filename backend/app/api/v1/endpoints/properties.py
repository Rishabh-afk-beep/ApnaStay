from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import get_optional_user
from app.core.config import get_settings
from app.models.schemas.common import PaginatedResponse
from app.models.schemas.property import PropertyCard, PropertyDetail, PropertySearchQuery
from app.models.schemas.user import UserProfile, UserRole
from app.repositories.property_repository import PropertyRepository
from app.services.cache_service import CacheService
from app.services.warmup_service import get_cached_search

router = APIRouter()
repo = PropertyRepository()
cache = CacheService()
_MAX_PAGE_SIZE = get_settings().max_page_size


@router.get("/search")
def search_properties(
    response: Response,
    city: str | None = None,
    college_id: str | None = None,
    radius_km: Annotated[float, Query(gt=0, le=20000)] = 2.0,
    property_type: str | None = None,
    gender: str | None = None,
    budget_min: Annotated[int | None, Query(ge=0)] = None,
    budget_max: Annotated[int | None, Query(ge=0)] = None,
    availability_status: str | None = None,
    amenities: Annotated[list[str], Query(max_length=20)] = [],
    sort: str = "newest",
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=_MAX_PAGE_SIZE)] = 20,
) -> PaginatedResponse[PropertyCard]:
    query = PropertySearchQuery(
        city=city,
        college_id=college_id,
        radius_km=radius_km,
        property_type=property_type,
        gender=gender,
        budget_min=budget_min,
        budget_max=budget_max,
        availability_status=availability_status,
        amenities=amenities,
        sort=sort,
        page=page,
        limit=limit,
    )
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    return get_cached_search(query)


@router.get("/{property_id}")
def get_property_detail(
    property_id: str,
    user: Annotated[UserProfile | None, Depends(get_optional_user)] = None,
) -> PropertyDetail:
    cache_key = f"cache:property:{property_id}"
    cached_detail = cache.get(cache_key)
    if cached_detail:
        item = PropertyDetail(**cached_detail)
    else:
        fetched = repo.get_detail(property_id)
        if fetched is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROPERTY_NOT_FOUND", "message": "Property not found"},
            )
        item = fetched
        cache.set(cache_key, item.model_dump(), ttl=3600)

    # Hide unpublished / pending / rejected listings from non-owners and non-admins
    is_privileged = user is not None and (user.role == UserRole.admin or user.uid == item.owner_uid)
    if item.visibility_status != "live" and not is_privileged:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PROPERTY_NOT_FOUND", "message": "Property not found"},
        )

    # Never expose owner direct contact numbers to unauthenticated guests
    if user is None:
        return item.model_copy(update={"owner_contact": None, "owner_whatsapp": None})

    return item
