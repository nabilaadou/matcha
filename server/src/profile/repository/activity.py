from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.profile.schemas.activity import (
    AddKind,
    ActivityEntry,
    HistoryKind,
    RemoveKind,
)


class ActivityRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def has_block(self, actor: UUID, target: UUID) -> bool:
        cursor = await self.connection.execute(
            "SELECT 1 FROM profile_activity WHERE actor_id = %s AND target_id = %s AND kind = 'block'",
            (actor, target),
        )
        return await cursor.fetchone() is not None

    async def record(self, actor: UUID, target: UUID, kind: AddKind) -> bool:
        cursor = await self.connection.execute(
            """
            INSERT INTO profile_activity (actor_id, target_id, kind)
            VALUES (%s, %s, %s) ON CONFLICT DO NOTHING RETURNING actor_id
            """,
            (actor, target, kind),
        )
        return await cursor.fetchone() is not None

    async def remove(self, actor: UUID, target: UUID, kind: RemoveKind) -> bool:
        cursor = await self.connection.execute(
            """
            DELETE FROM profile_activity WHERE actor_id = %s AND target_id = %s AND kind = %s
            RETURNING actor_id
            """,
            (actor, target, kind),
        )
        return await cursor.fetchone() is not None

    async def touch_view(self, actor: UUID, target: UUID) -> None:
        await self.connection.execute(
            """
            INSERT INTO profile_activity (actor_id, target_id, kind)
            VALUES (%s, %s, 'view') ON CONFLICT (actor_id, target_id, kind)
            DO UPDATE SET happened_at = now()
            """,
            (actor, target),
        )

    async def history(
        self, user_id: UUID, kind: HistoryKind, limit: int, offset: int
    ) -> list[ActivityEntry]:
        async with self.connection.cursor(row_factory=class_row(ActivityEntry)) as cursor:
            await cursor.execute(
                """
                SELECT u.id, u.username, u.first_name, u.last_name, a.happened_at
                FROM profile_activity a
                JOIN users u ON u.id = CASE WHEN %(outgoing)s THEN a.target_id ELSE a.actor_id END
                WHERE a.kind = %(kind)s AND
                      CASE WHEN %(outgoing)s THEN a.actor_id ELSE a.target_id END = %(id)s
                  AND NOT EXISTS (
                      SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                      AND ((b.actor_id = a.actor_id AND b.target_id = a.target_id)
                        OR (b.actor_id = a.target_id AND b.target_id = a.actor_id))
                  )
                ORDER BY a.happened_at DESC, u.id LIMIT %(limit)s OFFSET %(offset)s
                """,
                {
                    "id": user_id,
                    "kind": "view" if kind == "visited" else kind,
                    "outgoing": kind == "visited",
                    "limit": limit,
                    "offset": offset,
                },
            )
            return await cursor.fetchall()
