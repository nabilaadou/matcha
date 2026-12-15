from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, SecretStr

from src.auth.schemas.registration import Username


class LoginRequest(BaseModel):
    username: Username
    password: SecretStr = Field(min_length=1, max_length=128)


class GoogleIdentity(BaseModel):
    subject: str = Field(min_length=1)
    email: EmailStr


class SessionInfo(BaseModel):
    id: UUID
    user_id: UUID
    auth_method: str
    created_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class Principal:
    session_id: UUID
    user_id: UUID


@dataclass(frozen=True)
class Tokens:
    access: str
    refresh: str
    expires: int
