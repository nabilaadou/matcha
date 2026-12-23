import asyncio
import logging
from hashlib import sha256
from secrets import token_urlsafe
from smtplib import SMTPException
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from argon2.exceptions import Argon2Error, InvalidHashError
from fastapi import Depends
from psycopg import Error as PsycopgError
from pydantic import ValidationError
from redis.exceptions import RedisError

from src.auth.repository.account_token import AccountTokenRepository
from src.auth.repository.session import SessionRepository
from src.auth.repository.user import UserRepository
from src.auth.schemas.password_reset import ForgotPasswordRequest, ResetPasswordRequest
from src.auth.schemas.registration import RegistrationRequest
from src.auth.services.password import PasswordService
from src.core.settings import Settings, get_settings
from src.email.services.gmail import GmailService
from src.exceptions.business import (
    DuplicateRegistration,
    InvalidPasswordResetLink,
    InvalidVerificationLink,
    PasswordResetFailed,
    RegistrationFailed,
    VerificationDeliveryFailed,
    VerificationFailed,
)


logger = logging.getLogger(__name__)


class AccountService:
    def __init__(
        self,
        user_repository: Annotated[UserRepository, Depends()],
        account_token_repository: Annotated[AccountTokenRepository, Depends()],
        session_repository: Annotated[SessionRepository, Depends()],
        password_service: Annotated[PasswordService, Depends()],
        gmail_service: Annotated[GmailService, Depends()],
        settings: Annotated[Settings, Depends(get_settings)],
    ) -> None:
        self.user_repository = user_repository
        self.account_token_repository = account_token_repository
        self.session_repository = session_repository
        self.password_service = password_service
        self.gmail_service = gmail_service
        self.settings = settings

    def _verification_link(self, token: str) -> str:
            return f"{self.settings.email_verification_url}?{urlencode({'token': token})}"

    async def register(self, registration: RegistrationRequest) -> None:
        email = registration.email
        password = registration.password.get_secret_value()
        try:
            password_hash = await asyncio.to_thread(
                self.password_service.hash, password, registration.username, email
            )
            token = token_urlsafe(32)
            async with self.user_repository.connection.transaction():
                user_id = await self.user_repository.create(
                    email=email,
                    username=registration.username,
                    first_name=registration.first_name,
                    last_name=registration.last_name,
                    password_hash=password_hash,
                )
                if user_id is None:
                    existing = await self.user_repository.find_unverified_for_update(
                        email, registration.username
                    )
                    if existing is None:
                        raise DuplicateRegistration

                    user_id, existing_hash = existing
                    if not await asyncio.to_thread(
                        self.password_service.verify, existing_hash, password
                    ):
                        raise DuplicateRegistration

                await self.account_token_repository.save_verification(
                    user_id, email, sha256(token.encode()).digest()
                )
                await self.gmail_service.send_verification_email(email, self._verification_link(token))
        except (Argon2Error, InvalidHashError, PsycopgError, RedisError):
            raise RegistrationFailed from None
        except ValidationError:
            raise RegistrationFailed from None
        except (SMTPException, OSError, ValueError):
            raise VerificationDeliveryFailed from None

    async def verify_email(self, token: str) -> None:
            token_hash = sha256(token.encode()).digest()
            try:
                verified = await self.account_token_repository.verify_email(token_hash)
            except (PsycopgError, RedisError):
                raise VerificationFailed from None
            if not verified:
                raise InvalidVerificationLink

    async def verify_new_email(self, user_id: UUID, email: str) -> None:
        await self.account_token_repository.delete_reset(user_id)
        token = token_urlsafe(32)
        try:
            await self.account_token_repository.save_verification(
                user_id, email, sha256(token.encode()).digest()
            )
            await self.gmail_service.send_verification_email(email, self._verification_link(token))
        except (RedisError, SMTPException, OSError, ValueError):
            raise VerificationDeliveryFailed from None

    async def request_password_reset(self, account: ForgotPasswordRequest) -> None:
        token = token_urlsafe(32)
        email = await self.account_token_repository.save_reset(
            account.email, account.username, sha256(token.encode()).digest()
        )
        if email is None:
            return

        link = f"{self.settings.password_reset_url}#{urlencode({'token': token})}"
        try:
            await self.gmail_service.send_password_reset_email(email, link)
        except (SMTPException, OSError, ValueError, ValidationError):
            # Keep the same public response for all account lookups.
            logger.warning("Password reset email delivery failed")

    async def reset_password(self, request: ResetPasswordRequest) -> None:
        token_hash = sha256(request.token.encode()).digest()
        account = await self.account_token_repository.find_reset_account(token_hash)
        if account is None:
            raise InvalidPasswordResetLink
        user_id, username, email = account
        try:
            password_hash = await asyncio.to_thread(
                self.password_service.hash, request.password.get_secret_value(), username, email
            )
        except Argon2Error:
            raise PasswordResetFailed from None

        if not await self.account_token_repository.consume_reset(user_id, token_hash):
            raise InvalidPasswordResetLink
        await self.user_repository.update_password(user_id, password_hash)
        await self.session_repository.revoke_all(user_id)
