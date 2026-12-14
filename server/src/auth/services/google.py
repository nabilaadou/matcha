from hmac import digest

from authlib.common.errors import AuthlibBaseError
from authlib.integrations.starlette_client import OAuth
from authlib.integrations.starlette_client.apps import StarletteOAuth2App

from httpx2 import HTTPError
from joserfc.errors import JoseError

from src.core.settings import Settings
from src.exceptions.business import (
    GoogleAuthenticationFailed,
    GoogleLoginUnavailable,
    InvalidGoogleResponse,
)

GOOGLE_ISSUER = "https://accounts.google.com"
GOOGLE_TOKEN_ISSUERS = [GOOGLE_ISSUER, "accounts.google.com"]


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


async def create_google_login_url(settings: Settings, secret: str) -> str:
    try:
        google = get_google_client(settings)
        authorization = await google.create_authorization_url(
            redirect_uri=str(settings.google_redirect_uri),
            state=transaction_value(secret, b"state"),
            nonce=transaction_value(secret, b"nonce"),
            code_verifier=transaction_value(secret, b"pkce"),
        )
    except (HTTPError, AuthlibBaseError, JoseError, ValueError, RuntimeError):
        raise GoogleLoginUnavailable from None

    return authorization["url"]


async def authenticate_google(settings: Settings, code: str, secret: str) -> str:
    try:
        google = get_google_client(settings)
        token = await google.fetch_access_token(
            redirect_uri=str(settings.google_redirect_uri),
            code=code,
            code_verifier=transaction_value(secret, b"pkce"),
        )
        return await get_google_subject(
            google, token, transaction_value(secret, b"nonce"), settings.google_client_id
        )
    except (AuthlibBaseError, JoseError):
        raise GoogleAuthenticationFailed from None
    except (HTTPError, ValueError, RuntimeError):
        raise InvalidGoogleResponse from None


async def get_google_subject(
    google: StarletteOAuth2App, token: dict, nonce: str, client_id: str
) -> str:
    identity = await google.parse_id_token(
        token,
        nonce=nonce,
        claims_options={
            "iss": {"values": GOOGLE_TOKEN_ISSUERS},
            "aud": {"values": [client_id]},
        },
    )
    subject = identity.get("sub") if identity else None
    if not isinstance(subject, str) or not subject:
        raise InvalidGoogleResponse
    return subject


def transaction_value(secret: str, label: bytes) -> str:
    # Derive separate values so the public state and nonce never expose the PKCE verifier.
    return digest(secret.encode(), label, "sha256").hex()
