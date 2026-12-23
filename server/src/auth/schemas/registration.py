from typing import Annotated

from pydantic import BaseModel, Field, SecretStr, StringConstraints, field_validator

from src.auth.schemas.email import Mailbox

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[a-zA-Z0-9_]{3,32}$")
]


class RegistrationRequest(BaseModel):
    email: Mailbox
    username: Username
    first_name: Name
    last_name: Name
    password: SecretStr = Field(min_length=15, max_length=128)

    @field_validator("first_name", "last_name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("Names must contain only printable characters")
        return value


class VerifyEmailRequest(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
