from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.models.schemas.review import ReviewCreate, ReviewOut
from app.models.schemas.user import UserProfile
from app.repositories.property_repository import PropertyRepository
from app.repositories.review_repository import ReviewRepository
from app.services.cache_service import CacheService
from app.services.rate_limit import rate_limit

router = APIRouter()
repo = ReviewRepository()
property_repo = PropertyRepository()
cache = CacheService()


@router.post("/{property_id}/reviews", dependencies=[Depends(rate_limit("review", 10, 600))])
def create_review(
    property_id: str,
    payload: ReviewCreate,
    user: Annotated[UserProfile, Depends(get_current_user)],
) -> ReviewOut:
    property_item = property_repo.get_by_id(property_id)
    if property_item is None or property_item.visibility_status != "live":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "PROPERTY_NOT_FOUND", "message": "Property not found"},
        )
    if property_item.owner_uid == user.uid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "OWN_PROPERTY_REVIEW", "message": "You can't review your own property"},
        )
    review = repo.create(
        property_id=property_id,
        user_uid=user.uid,
        payload=payload,
        user_name=user.name or "Student",
    )
    cache.delete(f"cache:property:{property_id}")
    cache.invalidate_pattern("cache:search:*")
    return review


@router.get("/{property_id}/reviews")
def list_reviews(property_id: str) -> list[ReviewOut]:
    return repo.list_by_property(property_id)
