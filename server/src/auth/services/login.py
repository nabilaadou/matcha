import asyncio
from typing import Annotated

from argon2.exceptions import Argon2Error, InvalidHashError
from fastapi import Depends

from src.auth.repository.user import UserRepository
from src.auth.schemas.session import GoogleIdentity, LoginRequest, SessionInfo, Tokens
from src.auth.services.password import PasswordService
from src.auth.services.session import SessionService
from src.exceptions.business import AccountConflict, InvalidCredentials


class LoginService:
    def __init__(
        self,
        user_repository: Annotated[UserRepository, Depends()],
        password_service: Annotated[PasswordService, Depends()],
        session_service: Annotated[SessionService, Depends()],
    ) -> None:
        self.user_repository = user_repository
        self.password_service = password_service
        self.session_service = session_service

    async def login_password(
        self,
        login: LoginRequest,
    ) -> tuple[SessionInfo, Tokens]:
        credentials = await self.user_repository.find_credentials(login.username)
        if credentials is None:
            raise InvalidCredentials

        user_id, password_hash = credentials
        try:
            valid = await asyncio.to_thread(
                self.password_service.verify,
                password_hash,
                login.password.get_secret_value(),
            )
        except (Argon2Error, InvalidHashError):
            raise InvalidCredentials from None
        if not valid:
            raise InvalidCredentials
        return await self.session_service.create(user_id, "password")

    async def login_google(
        self,
        identity: GoogleIdentity,
    ) -> tuple[SessionInfo, Tokens]:
        user_id = await self.user_repository.get_or_create_google(
            identity.subject, identity.email.lower()
        )
        if user_id is None:
            raise AccountConflict
        return await self.session_service.create(user_id, "google")
