from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection

from src.core.database import get_database_connection


class EmailVerificationRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def save(
        self, user_id: UUID, email: str, token_hash: bytes
    ) -> None:
        await self.connection.execute(
            """
            INSERT INTO email_verifications (user_id, email, token_hash, expires_at)
            VALUES (%s, %s, %s, now() + interval '24 hours')
            ON CONFLICT (user_id) DO UPDATE SET
                email = EXCLUDED.email,
                token_hash = EXCLUDED.token_hash,
                created_at = now(),
                expires_at = EXCLUDED.expires_at
            """,
            (user_id, email, token_hash),
        )

    async def consume(self, token_hash: bytes) -> bool:
        # Lock the user first, matching the lock order when registration replaces a token.
        cursor = await self.connection.execute(
            """
            SELECT users.id FROM users
            JOIN email_verifications ON email_verifications.user_id = users.id
            WHERE email_verifications.token_hash = %s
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
            FROM email_verifications
            WHERE users.id = %s AND email_verifications.user_id = users.id
              AND email_verifications.token_hash = %s AND email_verifications.expires_at > now()
              AND users.email = email_verifications.email AND users.email_verified_at IS NULL
            """,
            (user_id, token_hash),
        )
        if verified.rowcount != 1:
            return False

        await self.connection.execute("DELETE FROM email_verifications WHERE user_id = %s", (user_id,))
        return True
