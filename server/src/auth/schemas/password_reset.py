from pydantic import BaseModel, EmailStr, Field, SecretStr

from src.auth.schemas.registration import Username


class ForgotPasswordRequest(BaseModel):
    email: EmailStr
    username: Username


class ResetPasswordRequest(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    password: SecretStr = Field(min_length=15, max_length=128)
