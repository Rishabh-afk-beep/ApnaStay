import re
from typing import Annotated, List, Literal, Optional

from pydantic import AfterValidator, BaseModel, Field, field_validator


def _require_web_url(value: Optional[str]) -> Optional[str]:
    """Allow only http(s) links, so a listing can never carry a javascript: or data: URL."""
    value = (value or "").strip()
    if not value or re.match(r"https?://", value, re.IGNORECASE):
        return value or None
    if re.match(r"[a-z][a-z0-9+.\-]*:", value, re.IGNORECASE):
        raise ValueError("must be a web link starting with https://")
    return f"https://{value}"


WebUrl = Annotated[Optional[str], AfterValidator(_require_web_url)]

# Only for data sent by owners: older saved listings must still load
Rent = Annotated[int, Field(gt=0, le=10_000_000)]
Charge = Annotated[int, Field(ge=0, le=10_000_000)]
Availability = Literal["available", "limited", "occupied", "full", "unavailable"]


class RoomOption(BaseModel):
    option_id: str = ""
    label: str  # single, 2-sharing, 3-sharing
    price: int
    deposit: Optional[int] = None
    available_count: int = 0
    status: str = "available"


class RoomOptionInput(RoomOption):
    price: Rent
    deposit: Optional[Charge] = None
    available_count: int = Field(default=0, ge=0, le=10_000)


class PropertyMetadata(BaseModel):
    # PG fields
    gender: Optional[str] = None
    mess_timing: Optional[str] = None
    gate_timing: Optional[str] = None
    warden_contact: Optional[str] = None
    # Flat fields
    bhk_type: Optional[str] = None
    furnishing: Optional[str] = None
    floor: Optional[int] = None
    total_floors: Optional[int] = None
    lift: Optional[bool] = None
    society_name: Optional[str] = None
    num_bathrooms: Optional[int] = None
    # Shop fields
    size_sqft: Optional[int] = None
    allowed_use_type: Optional[str] = None
    maintenance_charge: Optional[int] = None
    # Hostel fields
    total_capacity: Optional[int] = None
    study_hall: Optional[bool] = None
    curfew_time: Optional[str] = None
    warden_on_site: Optional[bool] = None
    # Single Room fields
    bathroom_type: Optional[str] = None
    kitchen_access: Optional[bool] = None
    furnished: Optional[str] = None
    # Co-living fields
    community_events: Optional[bool] = None
    coworking: Optional[bool] = None
    min_stay_duration: Optional[str] = None
    # Common extras
    parking_type: Optional[str] = None
    water_supply: Optional[str] = None


class PropertyCard(BaseModel):
    property_id: str
    owner_uid: Optional[str] = None
    title: str
    property_type: str
    primary_college_id: str
    address_text: Optional[str] = None
    rent_min: int
    rent_max: int
    security_deposit: int
    amenities: List[str] = Field(default_factory=list)
    rating_avg: float = 0.0
    rating_count: int = 0
    review_count: int = 0
    availability_status: str = "available"
    approval_status: str = "pending"
    visibility_status: str = "hidden"
    featured: bool = False
    cover_image_url: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)
    latitude: float
    longitude: float
    distance_km: Optional[float] = None
    gender: Optional[str] = None
    food_available: bool = False
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class LiveListing(PropertyCard):
    """A card plus what search needs to know about its rooms. Never sent to visitors."""

    vacant_rents: Optional[List[int]] = None  # None when the owner listed no separate rooms


class PropertyDetail(PropertyCard):
    description: Optional[str] = None
    food_menu: Optional[str] = None
    rules: Optional[str] = None
    published_at: Optional[str] = None
    room_options: List[RoomOption] = Field(default_factory=list)
    metadata: Optional[PropertyMetadata] = None
    college_ids: List[str] = Field(default_factory=list)
    # Owner-provided contact & extras
    owner_contact: Optional[str] = None
    owner_whatsapp: Optional[str] = None
    video_tour_url: Optional[str] = None
    available_from: Optional[str] = None
    nearby_landmarks: Optional[str] = None
    maintenance_charge: Optional[int] = None
    notice_period_days: Optional[int] = None
    preferred_tenant: Optional[str] = None


class PropertySearchQuery(BaseModel):
    city: Optional[str] = None
    college_id: Optional[str] = None
    radius_km: float = 2.0
    property_type: Optional[str] = None
    gender: Optional[str] = None
    budget_min: Optional[int] = None
    budget_max: Optional[int] = None
    availability_status: Optional[str] = None
    amenities: List[str] = Field(default_factory=list)
    sort: str = "newest"
    page: int = 1
    limit: int = 20


class OwnerPropertyCreate(BaseModel):
    title: str
    property_type: str
    primary_college_id: str
    description: Optional[str] = None
    address_text: str
    latitude: float
    longitude: float
    rent_min: Rent
    rent_max: Rent
    security_deposit: Charge
    amenities: List[str] = Field(default_factory=list)
    gender: Optional[str] = None
    food_available: bool = False
    food_menu: Optional[str] = None
    rules: Optional[str] = None
    image_urls: List[str] = Field(default_factory=list)
    cover_image_url: Optional[str] = None
    room_options: List[RoomOptionInput] = Field(default_factory=list)
    metadata: Optional[PropertyMetadata] = None
    # Owner-provided contact & extras
    owner_contact: Optional[str] = None
    owner_whatsapp: Optional[str] = None
    video_tour_url: WebUrl = None
    available_from: Optional[str] = None
    nearby_landmarks: Optional[str] = None
    maintenance_charge: Optional[Charge] = None
    notice_period_days: Optional[int] = Field(default=None, ge=0, le=3650)
    preferred_tenant: Optional[str] = None


class OwnerPropertyUpdate(BaseModel):
    title: Optional[str] = None
    property_type: Optional[str] = None
    primary_college_id: Optional[str] = None
    description: Optional[str] = None
    address_text: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    distance_km: Optional[float] = None
    rent_min: Optional[Rent] = None
    rent_max: Optional[Rent] = None
    security_deposit: Optional[Charge] = None
    amenities: Optional[List[str]] = None
    availability_status: Optional[Availability] = None
    gender: Optional[str] = None
    food_available: Optional[bool] = None
    food_menu: Optional[str] = None
    rules: Optional[str] = None
    image_urls: Optional[List[str]] = None
    cover_image_url: Optional[str] = None
    room_options: Optional[List[RoomOptionInput]] = None
    metadata: Optional[PropertyMetadata] = None
    # Owner-provided contact & extras
    owner_contact: Optional[str] = None
    owner_whatsapp: Optional[str] = None
    video_tour_url: WebUrl = None
    available_from: Optional[str] = None
    nearby_landmarks: Optional[str] = None
    maintenance_charge: Optional[Charge] = None
    notice_period_days: Optional[int] = Field(default=None, ge=0, le=3650)
    preferred_tenant: Optional[str] = None

    @field_validator(
        "title",
        "property_type",
        "primary_college_id",
        "latitude",
        "longitude",
        "rent_min",
        "rent_max",
        "security_deposit",
        "amenities",
        "availability_status",
        "food_available",
        "image_urls",
        "room_options",
        mode="before",
    )
    @classmethod
    def _required_when_sent(cls, value: object) -> object:
        """Leaving a field out keeps it. Saving null would make the listing, and any search it is in, unreadable."""
        if value is None:
            raise ValueError("must not be empty")
        return value
