from functools import lru_cache
from hmac import digest
from urllib.parse import urlsplit

from authlib.integrations.starlette_client import OAuth
from authlib.integrations.starlette_client.apps import StarletteOAuth2App

from src.core.settings import Settings

GOOGLE_ISSUER = "https://accounts.google.com"
GOOGLE_TOKEN_ISSUERS = [GOOGLE_ISSUER, "accounts.google.com"]


class InvalidGoogleResponse(Exception):
    pass


def get_google_client(settings: Settings) -> StarletteOAuth2App:
    return OAuth().register(
        "google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret.get_secret_value(),
        server_metadata_url=f"{GOOGLE_ISSUER}/.well-known/openid-configuration",
        client_kwargs={
            "scope": "openid email",
            "token_endpoint_auth_method": "client_secret_post",
            "code_challenge_method": "S256",
            "timeout": 10,
        },
    )

def transaction_value(secret: str, label: bytes) -> str:
    # Derive separate values so the public state and nonce never expose the PKCE verifier.
    return digest(secret.encode(), label, "sha256").hex()
