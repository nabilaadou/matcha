from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection

from src.core.database import get_database_connection


class AccountTokenRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def save_verification(
        self, user_id: UUID, email: str, token_hash: bytes
    ) -> None:
        await self.connection.execute(
            """
            INSERT INTO account_tokens (user_id, purpose, email, token_hash, expires_at)
            VALUES (%s, 'email_verification', %s, %s, now() + interval '24 hours')
            ON CONFLICT (user_id, purpose) DO UPDATE SET
                email = EXCLUDED.email,
                token_hash = EXCLUDED.token_hash,
                created_at = now(),
                expires_at = EXCLUDED.expires_at
            """,
            (user_id, email, token_hash),
        )

    async def consume_verification(self, token_hash: bytes) -> bool:
        # Lock the user first, matching the lock order when registration replaces a token.
        cursor = await self.connection.execute(
            """
            SELECT users.id FROM users
            JOIN account_tokens ON account_tokens.user_id = users.id
            WHERE account_tokens.purpose = 'email_verification' AND account_tokens.token_hash = %s
            FOR UPDATE OF users
            """,
            (token_hash,),
        )
        row = await cursor.fetchone()
        if row is None:
            return False

        user_id = row[0]
        verified = await self.connection.execute(
            """
            UPDATE users SET email_verified_at = now()
            FROM account_tokens
            WHERE users.id = %s AND account_tokens.user_id = users.id
              AND account_tokens.purpose = 'email_verification'
              AND account_tokens.token_hash = %s AND account_tokens.expires_at > now()
              AND users.email = account_tokens.email AND users.email_verified_at IS NULL
            """,
            (user_id, token_hash),
        )
        if verified.rowcount != 1:
            return False

        await self.connection.execute(
            "DELETE FROM account_tokens WHERE user_id = %s AND purpose = 'email_verification'",
            (user_id,),
        )
        return True

    async def save_reset(self, email: str, username: str, token_hash: bytes) -> bool:
        cursor = await self.connection.execute(
            """
            INSERT INTO account_tokens (user_id, purpose, token_hash, expires_at)
            SELECT id, 'password_reset', %s, now() + interval '30 minutes' FROM users
            WHERE email = %s AND username = %s
              AND email_verified_at IS NOT NULL AND password_hash IS NOT NULL
            FOR UPDATE
            ON CONFLICT (user_id, purpose) DO UPDATE SET
                token_hash = EXCLUDED.token_hash,
                expires_at = EXCLUDED.expires_at,
                created_at = now()
            WHERE account_tokens.created_at <= now() - interval '1 minute'
            """,
            (token_hash, email, username),
        )
        return cursor.rowcount == 1

    async def find_reset_account(self, token_hash: bytes) -> tuple[UUID, str, str] | None:
        cursor = await self.connection.execute(
            """
            SELECT users.id, users.username, users.email
            FROM users JOIN account_tokens ON account_tokens.user_id = users.id
            WHERE purpose = 'password_reset' AND token_hash = %s AND expires_at > clock_timestamp()
            FOR UPDATE OF users
            """,
            (token_hash,),
        )
        return await cursor.fetchone()

    async def consume_reset(self, user_id: UUID, token_hash: bytes) -> bool:
        cursor = await self.connection.execute(
            """
            DELETE FROM account_tokens
            WHERE user_id = %s AND purpose = 'password_reset'
              AND token_hash = %s AND expires_at > clock_timestamp()
            """,
            (user_id, token_hash),
        )
        return cursor.rowcount == 1

    async def delete_reset(self, user_id: UUID) -> None:
        await self.connection.execute(
            "DELETE FROM account_tokens WHERE user_id = %s AND purpose = 'password_reset'",
            (user_id,),
        )
