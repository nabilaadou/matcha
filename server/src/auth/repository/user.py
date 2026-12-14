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
