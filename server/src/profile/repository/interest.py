from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import scalar_row

from src.core.database import get_database_connection


class InterestRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def list_interests(self, user_id: UUID) -> list[str]:
        async with self.connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(
                "SELECT tag_name FROM user_interests WHERE user_id = %s ORDER BY tag_name",
                (user_id,),
            )
            return await cursor.fetchall()

    async def search(self, prefix: str) -> list[str]:
        async with self.connection.cursor(row_factory=scalar_row) as cursor:
            await cursor.execute(
                "SELECT name FROM interest_tags WHERE starts_with(name, %s) ORDER BY name",
                (prefix,),
            )
            return await cursor.fetchall()

    async def add(self, user_id: UUID, tags: list[str]) -> None:
        await self.connection.execute(
            """
            INSERT INTO interest_tags (name)
            SELECT tag FROM unnest(%s::text[]) AS tags(tag) ORDER BY tag
            ON CONFLICT (name) DO NOTHING
            """,
            (tags,),
        )
        await self.connection.execute(
            """
            INSERT INTO user_interests (user_id, tag_name)
            SELECT %s, tag FROM unnest(%s::text[]) AS tags(tag) ORDER BY tag
            ON CONFLICT (user_id, tag_name) DO NOTHING
            """,
            (user_id, tags),
        )

    async def remove(self, user_id: UUID, tags: list[str]) -> None:
        await self.connection.execute(
            "DELETE FROM user_interests WHERE user_id = %s AND tag_name = ANY(%s::text[])",
            (user_id, tags),
        )
