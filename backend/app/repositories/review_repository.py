from datetime import datetime, timezone
from typing import Dict, List

from app.models.schemas.review import ReviewCreate, ReviewOut
from app.repositories.firestore_client import get_firestore_client
from app.repositories.property_repository import PropertyRepository

_FALLBACK_REVIEWS: Dict[str, List[ReviewOut]] = {}


class ReviewRepository:
    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def create(
        self, property_id: str, user_uid: str, payload: ReviewCreate, user_name: str = "Student"
    ) -> ReviewOut:
        # One review per person per property: posting again replaces the earlier one.
        # The fixed ID also keeps two simultaneous submissions from both counting.
        previous = next((r for r in self.list_by_property(property_id) if r.user_uid == user_uid), None)
        review = ReviewOut(
            review_id=previous.review_id if previous else f"review_{property_id}_{user_uid}",
            property_id=property_id,
            user_uid=user_uid,
            user_name=user_name or "Student",
            rating=payload.rating,
            title=payload.title,
            comment=payload.comment,
            stay_status=payload.stay_status,
            moderation_status="visible",
            created_at=self._now(),
        )

        client = get_firestore_client()
        if client is None:
            others = [r for r in _FALLBACK_REVIEWS.get(property_id, []) if r.review_id != review.review_id]
            _FALLBACK_REVIEWS[property_id] = [*others, review]
        else:
            client.collection("reviews").document(review.review_id).set(review.model_dump())

        # Recompute property average rating and review count
        all_reviews = self.list_by_property(property_id)
        if all_reviews:
            avg_rating = sum(r.rating for r in all_reviews) / len(all_reviews)
            PropertyRepository().update_rating_stats(property_id, avg_rating, len(all_reviews))

        return review

    def list_by_property(self, property_id: str) -> List[ReviewOut]:
        client = get_firestore_client()
        if client is None:
            return self._latest_per_user(_FALLBACK_REVIEWS.get(property_id, []))

        docs = client.collection("reviews").where("property_id", "==", property_id).stream()
        return self._latest_per_user([ReviewOut(**doc.to_dict()) for doc in docs])

    @staticmethod
    def _latest_per_user(reviews: List[ReviewOut]) -> List[ReviewOut]:
        """Newest first, ignoring repeat reviews saved before the one-per-person rule."""
        latest: Dict[str, ReviewOut] = {}
        for review in sorted(reviews, key=lambda r: r.created_at, reverse=True):
            latest.setdefault(review.user_uid, review)
        return list(latest.values())


def fallback_review_count() -> int:
    return sum(len(items) for items in _FALLBACK_REVIEWS.values())
