from dataclasses import dataclass
from uuid import UUID


@dataclass
class Candidate:
    id: UUID
    first_name: str
    last_name: str
    fame_rating: int
    age: int
    city: str | None
    latitude: float
    longitude: float
    picture_id: UUID | None
    tags: list[str]
