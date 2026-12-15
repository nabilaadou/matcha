from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    StringConstraints,
    field_validator,
)

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Identity = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Biography = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: Name | None = None
    last_name: Name | None = None
    email: EmailStr | None = None
    gender: Identity | None = None
    sexual_preference: Identity | None = None
    biography: Biography | None = None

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
    profile_completed_at: datetime | None
