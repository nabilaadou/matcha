from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class BrowseQuery(BaseModel):
    sort: Literal["recommended", "age", "distance", "fame", "shared_tags", "interest_tags"] = (
        "recommended"
    )
    order: Literal["asc", "desc"] = "asc"
    min_age: int | None = Field(None, ge=0)
    max_age: int | None = Field(None, ge=0)
    min_fame: int | None = Field(None, ge=0)
    max_fame: int | None = Field(None, ge=0)
    min_shared_tags: int = Field(0, ge=0)
    max_shared_tags: int | None = Field(None, ge=0)
    max_distance_km: float | None = Field(None, ge=0, allow_inf_nan=False)
    city: str | None = Field(None, min_length=1, max_length=100)
    tag_match: Literal["all", "any"] = "all"
    tags: list[str] = Field(default_factory=list, max_length=30)
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)

    @model_validator(mode="after")
    def validate_ranges(self):
        for low, high in (
            (self.min_age, self.max_age),
            (self.min_fame, self.max_fame),
            (self.min_shared_tags, self.max_shared_tags),
        ):
            if low is not None and high is not None and low > high:
                raise ValueError("Minimum filter values must be at most their maximums")
        return self


class BrowseProfile(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    age: int
    city: str | None
    distance_km: float
    fame_rating: int
    shared_tags: list[str]
    tags: list[str]
    picture_id: UUID | None


class BrowsePage(BaseModel):
    items: list[BrowseProfile]
    total: int


class BrowseRequest(BrowseQuery):
    snapshot_id: UUID | None = None


class BrowseResult(BrowsePage):
    snapshot_id: UUID
