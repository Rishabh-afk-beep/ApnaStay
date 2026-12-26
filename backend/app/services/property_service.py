import math
from typing import List

from app.models.schemas.property import LiveListing, PropertyCard, PropertySearchQuery
from app.services.public_data import get_cached_colleges, get_cached_live_listings

# Owners, rooms and older clients use different words for the same thing
_FULL = {"full", "occupied", "unavailable"}


class PropertyService:
    @staticmethod
    def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        r = 6371.0
        d_lat = math.radians(lat2 - lat1)
        d_lon = math.radians(lon2 - lon1)
        a = (
            math.sin(d_lat / 2) ** 2
            + math.cos(math.radians(lat1))
            * math.cos(math.radians(lat2))
            * math.sin(d_lon / 2) ** 2
        )
        return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    @staticmethod
    def _matches_common_filters(item: LiveListing, query: PropertySearchQuery) -> bool:
        is_full = item.availability_status in _FULL or item.vacant_rents == []
        wants_full = query.availability_status in _FULL
        if wants_full and not is_full:
            return False
        if query.availability_status and not wants_full:
            if is_full or item.availability_status != query.availability_status:
                return False

        low = query.budget_min if query.budget_min is not None else 0
        high = query.budget_max if query.budget_max is not None else math.inf
        if item.vacant_rents is None or wants_full:
            if item.rent_max < low or item.rent_min > high:
                return False
        elif low > 0 or high < math.inf:
            # The budget has to fit a room that is actually free, not just the listing's price range
            if not any(low <= rent <= high for rent in item.vacant_rents):
                return False

        return set(query.amenities).issubset(item.amenities)

    @staticmethod
    def _sort_items(items: List[PropertyCard], sort_by: str, default_nearest: bool = False) -> None:
        if sort_by == "lowest_price":
            items.sort(key=lambda x: x.rent_min)
        elif sort_by == "highest_rated":
            items.sort(key=lambda x: x.rating_avg, reverse=True)
        elif sort_by == "popular":
            items.sort(key=lambda x: x.review_count + x.rating_count, reverse=True)
        elif sort_by == "nearest" or (default_nearest and sort_by != "newest"):
            items.sort(key=lambda x: x.distance_km if x.distance_km is not None else 9999)
        else:
            items.sort(key=lambda x: x.created_at or "", reverse=True)

    def search(self, query: PropertySearchQuery) -> tuple[List[PropertyCard], int]:
        """Returns (paginated items, total count before pagination).

        Filters the cached listings in memory, so varying the filters never causes extra database reads.
        """
        colleges = {c.college_id: c for c in get_cached_colleges()}
        city = (query.city or "").strip().casefold()
        college = colleges.get(query.college_id) if query.college_id else None
        if query.college_id and (college is None or (city and college.city.casefold() != city)):
            return [], 0

        filtered: List[LiveListing] = []
        for item in get_cached_live_listings():
            if query.property_type and item.property_type != query.property_type:
                continue
            if query.gender and query.gender != "any" and item.gender not in (query.gender, "any", None):
                continue

            if college is not None:
                if item.primary_college_id != college.college_id:
                    continue
                if not (item.latitude == 0.0 and item.longitude == 0.0):
                    distance = self._haversine_km(college.latitude, college.longitude, item.latitude, item.longitude)
                    if distance > query.radius_km:
                        continue
                    item.distance_km = round(distance, 2)
                elif query.radius_km < 9999:
                    # If coords aren't set and user filtered by strict radius, skip
                    continue
            elif city:
                item_college = colleges.get(item.primary_college_id)
                if item_college is None or item_college.city.casefold() != city:
                    continue

            if self._matches_common_filters(item, query):
                filtered.append(item)

        self._sort_items(filtered, query.sort, default_nearest=college is not None)

        total = len(filtered)
        start = (query.page - 1) * query.limit
        return filtered[start : start + query.limit], total
