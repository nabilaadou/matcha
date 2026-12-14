from functools import lru_cache

from fastapi import HTTPException
from pydantic import Field, HttpUrl, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
    )

    google_client_id: str = Field(min_length=1)
    google_client_secret: SecretStr = Field(min_length=1)
    google_redirect_uri: HttpUrl = HttpUrl("http://localhost:8000/auth/callback")
    session_secret_key: SecretStr = Field(min_length=32)

    @field_validator("google_redirect_uri")
    @classmethod
    def validate_redirect_uri(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme == "http" and url.host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise ValueError("Google redirect URI must use HTTPS outside local development")
        if any(part is not None for part in (url.query, url.fragment, url.username, url.password)):
            raise ValueError("Google redirect URI must not contain a query, fragment, or credentials")
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError:
        raise HTTPException(
            status_code=503,
            detail="Google sign-in is not configured",
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        ) from None
