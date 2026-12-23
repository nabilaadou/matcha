import json
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from psycopg import AsyncConnection
from redis.asyncio import Redis

from src.auth.repository.user import UserRepository
from src.core.database import get_database_connection

VERIFICATION_TTL_SECONDS = 24 * 60 * 60
VERIFICATION_USER_PREFIX = "auth:email-verification:user:"
VERIFICATION_TOKEN_PREFIX = "auth:email-verification:token:"

RESET_TTL_SECONDS = 30 * 60
RESET_COOLDOWN_SECONDS = 60
RESET_USER_PREFIX = "auth:password-reset:user:"
RESET_TOKEN_PREFIX = "auth:password-reset:token:"
RESET_COOLDOWN_PREFIX = "auth:password-reset:cooldown:"


def get_redis(request: Request) -> Redis:
    return request.app.state.redis


class AccountTokenRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
        redis: Annotated[Redis, Depends(get_redis)],
        users: Annotated[UserRepository, Depends()],
    ) -> None:
        self.connection = connection
        self.redis = redis
        self.users = users

    async def save_verification(self, user_id: UUID, email: str, token_hash: bytes) -> None:
        user_key = f"{VERIFICATION_USER_PREFIX}{user_id}"
        digest = token_hash.hex()
        token_key = f"{VERIFICATION_TOKEN_PREFIX}{digest}"
        async with self.redis.pipeline(transaction=True) as pipeline:
            pipeline.set(token_key, str(user_id), ex=VERIFICATION_TTL_SECONDS)
            pipeline.set(user_key, json.dumps([digest, email]), ex=VERIFICATION_TTL_SECONDS)
            await pipeline.execute()

    async def verify_email(self, token_hash: bytes) -> bool:
        digest = token_hash.hex()
        owner = await self.redis.get(f"{VERIFICATION_TOKEN_PREFIX}{digest}")
        if owner is None:
            return False

        user_id = UUID(owner.decode())
        if not await self.users.lock_unverified(user_id):
            return False

        current = await self.redis.get(f"{VERIFICATION_USER_PREFIX}{user_id}")
        if current is None:
            return False
        current_digest, email = json.loads(current)
        if current_digest != digest:
            return False

        # The database enforces single use. Keep the Redis keys until expiry
        # so a database rollback does not burn an otherwise valid link.
        return await self.users.mark_email_verified(user_id, email)

    async def save_reset(self, email: str, username: str, token_hash: bytes) -> str | None:
        cursor = await self.connection.execute(
            """
            SELECT id, email, password_hash FROM users
            WHERE username = %s
              AND email = %s
              AND email_verified_at IS NOT NULL AND password_hash IS NOT NULL
            FOR UPDATE
            """,
            (username, email),
        )
        account = await cursor.fetchone()
        if account is None:
            return None

        user_id, stored_email, password_hash = account
        user_key = f"{RESET_USER_PREFIX}{user_id}"
        cooldown_key = f"{RESET_COOLDOWN_PREFIX}{user_id}"
        if await self.redis.exists(cooldown_key):
            return None

        digest = token_hash.hex()
        password_fingerprint = sha256(password_hash.encode()).hexdigest()
        async with self.redis.pipeline(transaction=True) as pipeline:
            pipeline.set(f"{RESET_TOKEN_PREFIX}{digest}", str(user_id), ex=RESET_TTL_SECONDS)
            pipeline.set(user_key, f"{digest}:{password_fingerprint}", ex=RESET_TTL_SECONDS)
            pipeline.set(cooldown_key, "1", ex=RESET_COOLDOWN_SECONDS)
            await pipeline.execute()
        return stored_email

    async def find_reset_account(self, token_hash: bytes) -> tuple[UUID, str, str] | None:
        digest = token_hash.hex()
        owner = await self.redis.get(f"{RESET_TOKEN_PREFIX}{digest}")
        if owner is None:
            return None

        user_id = UUID(owner.decode())
        cursor = await self.connection.execute(
            """
            SELECT id, username, email, password_hash FROM users
            WHERE id = %s AND email_verified_at IS NOT NULL AND password_hash IS NOT NULL
            FOR UPDATE
            """,
            (user_id,),
        )
        account = await cursor.fetchone()
        if account is None:
            return None

        user_id, username, email, password_hash = account
        password_fingerprint = sha256(password_hash.encode()).hexdigest()
        expected = f"{digest}:{password_fingerprint}".encode()
        if await self.redis.get(f"{RESET_USER_PREFIX}{user_id}") != expected:
            return None

        # A committed password change invalidates the token. Leave the Redis
        # keys to expire so a rolled-back password change can be retried.
        return user_id, username, email

    async def delete_reset(self, user_id: UUID) -> None:
        user_key = f"{RESET_USER_PREFIX}{user_id}"
        reset = await self.redis.get(user_key)
        if reset is not None:
            digest = reset.decode().partition(":")[0]
            await self.redis.delete(
                user_key, f"{RESET_TOKEN_PREFIX}{digest}", f"{RESET_COOLDOWN_PREFIX}{user_id}"
            )
