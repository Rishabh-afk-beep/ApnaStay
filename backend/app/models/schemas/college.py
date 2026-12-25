from typing import Optional

from pydantic import BaseModel, ConfigDict


class _CollegeModel(BaseModel):
    """Trims text, because stray spaces typed into the admin form would break city matching."""

    model_config = ConfigDict(str_strip_whitespace=True)


class CollegeOut(_CollegeModel):
    college_id: str
    name: str
    short_name: Optional[str] = None
    address: Optional[str] = None
    city: str
    state: str
    latitude: float
    longitude: float
    status: str = "active"
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class CollegeCreate(_CollegeModel):
    name: str
    short_name: Optional[str] = None
    address: Optional[str] = None
    city: str
    state: str
    latitude: float
    longitude: float


class CollegeUpdate(_CollegeModel):
    name: Optional[str] = None
    short_name: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    status: Optional[str] = None
