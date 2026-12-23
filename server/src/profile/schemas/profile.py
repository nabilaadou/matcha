from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    computed_field,
    field_validator,
)

from src.auth.schemas.email import Mailbox

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Identity = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
SexualPreference = Literal["bisexual", "heterosexual", "homosexual"]
PREFERENCE_ALIASES = {"straight": "heterosexual", "gay": "homosexual", "lesbian": "homosexual"}
Biography = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: Name | None = None
    last_name: Name | None = None
    email: Mailbox | None = None
    gender: Identity | None = None
    sexual_preference: SexualPreference | None = None
    biography: Biography | None = None
    birth_date: date | None = None

    @field_validator("birth_date")
    @classmethod
    def reject_future_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value > date.today():
            raise ValueError("Birth date cannot be in the future")
        return value

    @field_validator("sexual_preference", mode="before")
    @classmethod
    def normalize_preference(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip().lower()
            return PREFERENCE_ALIASES.get(value, value)
        return value

    @field_validator("email", "sexual_preference")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Omit this field to keep its value or send a valid replacement")
        return value


class ProfileResponse(BaseModel):
    first_name: str | None
    last_name: str | None
    email: str | None
    email_verified_at: datetime | None
    gender: str | None
    sexual_preference: str
    biography: str | None
    birth_date: date | None
    fame_rating: int
    missing_fields: list[str]


class PublicProfile(BaseModel):
    id: UUID
    username: str | None
    first_name: str | None
    last_name: str | None
    age: int | None
    gender: str | None
    sexual_preference: str
    biography: str | None
    city: str | None
    fame_rating: int
    tags: list[str]
    picture_ids: list[UUID]
    last_seen_at: datetime | None
    liked: bool
    liked_by: bool

    @computed_field
    @property
    def connected(self) -> bool:
        return self.liked and self.liked_by


@dataclass
class Profile:
    first_name: str | None
    last_name: str | None
    email: str | None
    email_verified_at: datetime | None
    gender: str | None
    sexual_preference: str
    biography: str | None
    birth_date: date | None
    fame_rating: int
    has_primary_picture: bool
    has_interests: bool
    has_location: bool

    @property
    def missing_fields(self) -> list[str]:
        preference = self.sexual_preference.strip().lower()
        preference = PREFERENCE_ALIASES.get(preference, preference)
        checks = {
            "first name": self.first_name,
            "last name": self.last_name,
            "verified email": self.email_verified_at,
            "gender": self.gender,
            "sexual preference": preference in ("bisexual", "heterosexual", "homosexual"),
            "birth date": self.birth_date,
            "biography": self.biography,
            "interest": self.has_interests,
            "profile picture": self.has_primary_picture,
            "location": self.has_location,
        }
        return [name for name, present in checks.items() if not present]
