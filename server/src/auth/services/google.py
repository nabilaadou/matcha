from hmac import digest
from typing import Annotated

from authlib.common.errors import AuthlibBaseError
from authlib.integrations.starlette_client import OAuth
from authlib.integrations.starlette_client.apps import StarletteOAuth2App
from fastapi import Depends
from httpx2 import HTTPError
from joserfc.errors import JoseError

from src.auth.schemas.session import GoogleIdentity
from src.core.settings import Settings, get_settings
from src.exceptions.business import (
    GoogleAuthenticationFailed,
    GoogleLoginUnavailable,
    InvalidGoogleResponse,
)

GOOGLE_ISSUER = "https://accounts.google.com"
GOOGLE_TOKEN_ISSUERS = [GOOGLE_ISSUER, "accounts.google.com"]


class GoogleService:
    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        self.settings = settings

    def _client(self) -> StarletteOAuth2App:
        return OAuth().register(
            "google",
            client_id=self.settings.google_client_id,
            client_secret=self.settings.google_client_secret.get_secret_value(),
            server_metadata_url=f"{GOOGLE_ISSUER}/.well-known/openid-configuration",
            client_kwargs={
                "scope": "openid email",
                "token_endpoint_auth_method": "client_secret_post",
                "code_challenge_method": "S256",
                "timeout": 10,
            },
        )

    async def create_login_url(self, secret: str) -> str:
        try:
            google = self._client()
            authorization = await google.create_authorization_url(
                redirect_uri=str(self.settings.google_redirect_uri),
                state=self.transaction_value(secret, b"state"),
                nonce=self.transaction_value(secret, b"nonce"),
                code_verifier=self.transaction_value(secret, b"pkce"),
            )
        except (HTTPError, AuthlibBaseError, JoseError, ValueError, RuntimeError):
            raise GoogleLoginUnavailable from None

        return authorization["url"]

    async def authenticate(self, code: str, secret: str) -> GoogleIdentity:
        try:
            google = self._client()
            token = await google.fetch_access_token(
                redirect_uri=str(self.settings.google_redirect_uri),
                code=code,
                code_verifier=self.transaction_value(secret, b"pkce"),
            )
            return await self._identity(
                google,
                token,
                self.transaction_value(secret, b"nonce"),
                self.settings.google_client_id,
            )
        except (AuthlibBaseError, JoseError):
            raise GoogleAuthenticationFailed from None
        except (HTTPError, ValueError, RuntimeError):
            raise InvalidGoogleResponse from None

    @staticmethod
    async def _identity(
        google: StarletteOAuth2App, token: dict, nonce: str, client_id: str
    ) -> GoogleIdentity:
        identity = await google.parse_id_token(
            token,
            nonce=nonce,
            claims_options={
                "iss": {"values": GOOGLE_TOKEN_ISSUERS},
                "aud": {"values": [client_id]},
            },
        )
        if not identity or identity.get("email_verified") is not True:
            raise GoogleAuthenticationFailed
        return GoogleIdentity(subject=identity.get("sub"), email=identity.get("email"))

    @staticmethod
    def transaction_value(secret: str, label: bytes) -> str:
        # Derive separate values so the public state and nonce never expose the PKCE verifier.
        return digest(secret.encode(), label, "sha256").hex()
