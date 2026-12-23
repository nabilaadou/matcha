from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.auth.schemas.session import SessionInfo
from src.core.database import get_database_connection


class SessionRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def create(
        self, session_id: UUID, user_id: UUID, method: str, token_hash: bytes, expires: datetime
    ) -> SessionInfo:
        async with self.connection.cursor(row_factory=class_row(SessionInfo)) as cursor:
            await cursor.execute(
                """
                INSERT INTO sessions (id, user_id, auth_method, token_hash, expires_at)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, user_id, auth_method, created_at, expires_at
                """,
                (session_id, user_id, method, token_hash, expires),
            )
            return await cursor.fetchone()

    async def rotate(
        self, session_id: UUID, user_id: UUID, previous: bytes, replacement: bytes
    ) -> SessionInfo | None:
        async with self.connection.cursor(row_factory=class_row(SessionInfo)) as cursor:
            await cursor.execute(
                """
                UPDATE sessions SET token_hash = %s
                WHERE id = %s AND user_id = %s AND token_hash = %s
                  AND revoked_at IS NULL AND expires_at > now()
                RETURNING id, user_id, auth_method, created_at, expires_at
                """,
                (replacement, session_id, user_id, previous),
            )
            return await cursor.fetchone()

    async def is_active(self, session_id: UUID, user_id: UUID) -> bool:
        cursor = await self.connection.execute(
            """
            SELECT 1 FROM sessions WHERE id = %s AND user_id = %s
              AND revoked_at IS NULL AND expires_at > now()
            """,
            (session_id, user_id),
        )
        return await cursor.fetchone() is not None

    async def mark_seen(self, session_id: UUID, user_id: UUID) -> None:
        await self.connection.execute(
            "UPDATE sessions SET last_seen_at = now() WHERE id = %s AND user_id = %s",
            (session_id, user_id),
        )

    async def list_active(self, user_id: UUID) -> list[SessionInfo]:
        async with self.connection.cursor(row_factory=class_row(SessionInfo)) as cursor:
            await cursor.execute(
                """
                SELECT id, user_id, auth_method, created_at, expires_at FROM sessions
                WHERE user_id = %s AND revoked_at IS NULL AND expires_at > now()
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
            return await cursor.fetchall()

    async def revoke(
        self, session_id: UUID, user_id: UUID, refresh_hash: bytes | None = None
    ) -> None:
        await self.connection.execute(
            """
            UPDATE sessions SET revoked_at = now()
            WHERE id = %s AND user_id = %s AND revoked_at IS NULL
              AND (%s::bytea IS NULL OR token_hash = %s)
            """,
            (session_id, user_id, refresh_hash, refresh_hash),
        )

    async def revoke_all(self, user_id: UUID) -> None:
        await self.connection.execute(
            "UPDATE sessions SET revoked_at = now() WHERE user_id = %s AND revoked_at IS NULL",
            (user_id,),
        )
