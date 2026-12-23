from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection

from src.core.database import get_database_connection


class UserRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def create(
        self,
        *,
        email: str,
        username: str,
        first_name: str,
        last_name: str,
        password_hash: str,
    ) -> UUID | None:
        cursor = await self.connection.execute(
            """
            INSERT INTO users (email, username, first_name, last_name, password_hash)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            RETURNING id
            """,
            (email, username, first_name, last_name, password_hash),
        )
        row = await cursor.fetchone()
        return row[0] if row else None

    async def find_unverified_for_update(
        self, email: str, username: str
    ) -> tuple[UUID, str] | None:
        cursor = await self.connection.execute(
            """
            SELECT id, password_hash FROM users
            WHERE email = %s AND username = %s
              AND email_verified_at IS NULL AND password_hash IS NOT NULL
            FOR UPDATE
            """,
            (email, username),
        )
        return await cursor.fetchone()

    async def find_credentials(self, username: str) -> tuple[UUID, str] | None:
        cursor = await self.connection.execute(
            """
            SELECT id, password_hash FROM users
            WHERE username = %s AND password_hash IS NOT NULL AND email_verified_at IS NOT NULL
            FOR UPDATE
            """,
            (username,),
        )
        return await cursor.fetchone()

    async def get_or_create_google(self, subject: str, email: str) -> UUID | None:
        cursor = await self.connection.execute(
            "SELECT id FROM users WHERE google_subject = %s", (subject,)
        )
        row = await cursor.fetchone()
        if row:
            return row[0]

        cursor = await self.connection.execute(
            """
            INSERT INTO users (google_subject, email, email_verified_at)
            VALUES (%s, %s, now()) ON CONFLICT DO NOTHING RETURNING id
            """,
            (subject, email),
        )
        row = await cursor.fetchone()
        return row[0] if row else None

    async def update_password(self, user_id: UUID, password_hash: str) -> None:
        await self.connection.execute(
            "UPDATE users SET password_hash = %s WHERE id = %s", (password_hash, user_id)
        )

    async def lock_unverified(self, user_id: UUID) -> bool:
        cursor = await self.connection.execute(
            "SELECT id FROM users WHERE id = %s AND email_verified_at IS NULL FOR UPDATE",
            (user_id,),
        )
        return await cursor.fetchone() is not None

    async def mark_email_verified(self, user_id: UUID, email: str) -> bool:
        cursor = await self.connection.execute(
            """
            UPDATE users SET email_verified_at = now()
            WHERE id = %s AND email = %s AND email_verified_at IS NULL
            """,
            (user_id, email),
        )
        return cursor.rowcount == 1
