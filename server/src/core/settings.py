from functools import lru_cache
from urllib.parse import quote

from pydantic import Field, HttpUrl, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_ignore_empty=True,
        extra="ignore",
        frozen=True,
        hide_input_in_errors=True,
    )

    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    locationiq_token: SecretStr
    azurite_account: str = Field(min_length=1)
    azurite_key: SecretStr = Field(min_length=1)
    blob_endpoint: str = Field(min_length=1)
    blob_container: str = Field(min_length=1)
    blob_picture_prefix: str = ""
    google_client_id: str = Field(min_length=1)
    google_client_secret: SecretStr = Field(min_length=1)
    google_redirect_uri: HttpUrl
    session_secret_key: SecretStr = Field(min_length=32)
    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(ge=1, le=65535)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)
    postgres_sslmode: str = Field(min_length=1)
    postgres_db: str = Field(min_length=1)
    client_url: HttpUrl
    gmail_smtp_username: str = Field(min_length=1)
    gmail_smtp_app_password: SecretStr = Field(min_length=1)
    email_verification_url: HttpUrl
    password_reset_url: HttpUrl

    @property
    def database_url(self) -> SecretStr:
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password.get_secret_value(), safe="")
        database = quote(self.postgres_db, safe="")
        host = self.postgres_host
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        return SecretStr(
            f"postgresql://{user}:{password}@{host}:{self.postgres_port}/{database}?sslmode={quote(self.postgres_sslmode, safe='')}"
        )

    @field_validator("client_url")
    @classmethod
    def validate_client_origin(cls, url: HttpUrl) -> HttpUrl:
        if url.path != "/" or any(
            part is not None for part in (url.query, url.fragment, url.username, url.password)
        ):
            raise ValueError("CLIENT_URL must contain only the scheme, host and optional port")
        return url

    @field_validator("google_redirect_uri")
    @classmethod
    def validate_redirect_uri(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme == "http" and url.host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise ValueError("Google redirect URI must use HTTPS outside local development")
        if any(part is not None for part in (url.query, url.fragment, url.username, url.password)):
            raise ValueError("Google redirect URI must not contain a query, fragment, or credentials")
        return url

    @field_validator("email_verification_url", "password_reset_url")
    @classmethod
    def validate_email_link_url(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme == "http" and url.host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise ValueError("Email link URL must use HTTPS outside local development")
        if any(part is not None for part in (url.query, url.fragment, url.username, url.password)):
            raise ValueError("Email link URL must not contain a query, fragment, or credentials")
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
