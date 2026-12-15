from hashlib import sha256
from hmac import digest
from time import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends
from joserfc import jwt
from joserfc.errors import JoseError
from joserfc.jwk import OctKey

from src.auth.schemas.session import Principal, Tokens
from src.core.settings import Settings, get_settings
from src.exceptions.business import InvalidSession

TokenKind = Literal["access", "refresh"]


class JWTService:
    ACCESS_SECONDS = 15 * 60

    def __init__(self, settings: Annotated[Settings, Depends(get_settings)]) -> None:
        secret = settings.session_secret_key.get_secret_value().encode()
        self._keys = {
            kind: OctKey.import_key(digest(secret, f"matcha:jwt:{kind}".encode(), "sha256"))
            for kind in ("access", "refresh")
        }

    @staticmethod
    def hash_token(token: str) -> bytes:
        return sha256(token.encode()).digest()

    def _sign(self, principal: Principal, kind: TokenKind, now: int, expires: int) -> str:
        return jwt.encode(
            {"alg": "HS256"},
            {
                "sub": str(principal.user_id),
                "sid": str(principal.session_id),
                "iat": now,
                "kind": kind,
                "exp": expires,
                "jti": str(uuid4()),
            },
            self._keys[kind],
        )

    def issue(self, principal: Principal, expires: int) -> Tokens:
        now = int(time())
        return Tokens(
            self._sign(principal, "access", now, min(now + self.ACCESS_SECONDS, expires)),
            self._sign(principal, "refresh", now, expires),
            expires,
        )

    def decode(self, token: str | None, kind: TokenKind) -> tuple[Principal, int]:
        if not token:
            raise InvalidSession
        try:
            claims = jwt.decode(token, self._keys[kind], algorithms=["HS256"]).claims
            if claims["kind"] != kind or claims["exp"] <= time():
                raise InvalidSession
            return Principal(UUID(claims["sid"]), UUID(claims["sub"])), claims["exp"]
        except (JoseError, ValueError, TypeError, KeyError, AttributeError):
            raise InvalidSession from None
