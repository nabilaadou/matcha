from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection, sql
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.user.models.profile import Profile


class ProfileRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def get(self, user_id: UUID) -> Profile | None:
        async with self.connection.cursor(row_factory=class_row(Profile)) as cursor:
            await cursor.execute(
                """
                SELECT first_name, last_name, email, email_verified_at, gender, sexual_preference,
                       biography, profile_completed_at
                FROM users WHERE id = %s
                """,
                (user_id,),
            )
            return await cursor.fetchone()

    async def lock(self, user_id: UUID) -> bool:
        cursor = await self.connection.execute(
            "SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,)
        )
        return await cursor.fetchone() is not None

    async def update(self, user_id: UUID, fields: dict[str, str | None]) -> None:
        if not fields:
            return
        assignments = []
        parameters: list[str | UUID | None] = []
        for column_name, value in fields.items():
            column = sql.Identifier(column_name)
            assignments.append(sql.SQL("{} = %s").format(column))
            parameters.append(value)

        set_clause = sql.SQL(", ").join(assignments)
        query = sql.SQL("UPDATE users SET {} WHERE id = %s").format(set_clause)
        parameters.append(user_id)
        await self.connection.execute(query, parameters)

    async def set_completion(self, user_id: UUID, complete: bool) -> None:
        await self.connection.execute(
            """
            UPDATE users SET profile_completed_at =
                CASE WHEN %s THEN COALESCE(profile_completed_at, now()) ELSE NULL END
            WHERE id = %s
            """,
            (complete, user_id),
        )
