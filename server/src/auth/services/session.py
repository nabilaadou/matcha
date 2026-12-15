from datetime import UTC, datetime
from time import time
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import Depends

from src.auth.repository.session import SessionRepository
from src.auth.schemas.session import Principal, SessionInfo, Tokens
from src.auth.services.jwt import JWTService
from src.exceptions.business import InvalidSession


class SessionService:
    SESSION_SECONDS = 30 * 24 * 60 * 60 # 30 days

    def __init__(
        self,
        session_repository: Annotated[SessionRepository, Depends()],
        jwt_service: Annotated[JWTService, Depends()],
    ) -> None:
        self.session_repository = session_repository
        self.jwt_service = jwt_service

    async def current(self, access: str | None) -> Principal:
        principal, _ = self.jwt_service.decode(access, "access")
        if not await self.session_repository.is_active(principal.session_id, principal.user_id):
            raise InvalidSession
        return principal

    async def create(self, user_id: UUID, method: str) -> tuple[SessionInfo, Tokens]:
        principal = Principal(uuid4(), user_id)
        tokens = self.jwt_service.issue(principal, int(time()) + self.SESSION_SECONDS)
        session = await self.session_repository.create(
            principal.session_id,
            user_id,
            method,
            self.jwt_service.hash_token(tokens.refresh),
            datetime.fromtimestamp(tokens.expires, UTC),
        )
        return session, tokens

    async def refresh(self, refresh: str | None) -> tuple[SessionInfo, Tokens]:
        if not refresh:
            raise InvalidSession
        principal, expires = self.jwt_service.decode(refresh, "refresh")
        tokens = self.jwt_service.issue(principal, expires)
        session = await self.session_repository.rotate(
            principal.session_id,
            principal.user_id,
            self.jwt_service.hash_token(refresh),
            self.jwt_service.hash_token(tokens.refresh),
        )
        if session is None:
            raise InvalidSession
        return session, tokens

    async def logout(
        self,
        refresh: str | None,
        access: str | None,
    ) -> None:
        # Allow logout after access expiry and always let the caller clear stale cookies.
        for token, kind in ((access, "access"), (refresh, "refresh")):
            if not token:
                continue
            try:
                principal, _ = self.jwt_service.decode(token, kind)
            except InvalidSession:
                continue
            refresh_hash = self.jwt_service.hash_token(token) if kind == "refresh" else None
            await self.session_repository.revoke(
                principal.session_id, principal.user_id, refresh_hash
            )
            return

    async def list_active(self, current: Principal) -> list[SessionInfo]:
        return await self.session_repository.list_active(current.user_id)

    async def revoke(self, current: Principal, session_id: UUID) -> None:
        await self.session_repository.revoke(session_id, current.user_id)
