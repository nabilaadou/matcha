from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.profile.schemas.picture import Picture


class PictureRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def list_pictures(self, user_id: UUID) -> list[Picture]:
        async with self.connection.cursor(row_factory=class_row(Picture)) as cursor:
            await cursor.execute(
                """
                SELECT id, is_profile_picture FROM profile_pictures
                WHERE user_id = %s ORDER BY created_at, id
                """,
                (user_id,),
            )
            return await cursor.fetchall()

    async def get_visible_primary(self, viewer_id: UUID, user_id: UUID) -> UUID | None:
        cursor = await self.connection.execute(
            """
            SELECT p.id
            FROM profile_pictures p JOIN users u ON u.id = p.user_id
            WHERE p.user_id = %(user)s AND p.is_profile_picture
              AND u.email_verified_at IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                  AND ((b.actor_id = %(viewer)s AND b.target_id = %(user)s)
                    OR (b.actor_id = %(user)s AND b.target_id = %(viewer)s))
              )
            """,
            {"viewer": viewer_id, "user": user_id},
        )
        row = await cursor.fetchone()
        return row[0] if row else None

    async def create(self, user_id: UUID, picture: Picture) -> None:
        await self.connection.execute(
            "INSERT INTO profile_pictures (user_id, id, is_profile_picture) VALUES (%s, %s, %s)",
            (user_id, picture.id, picture.is_profile_picture),
        )

    async def select_primary(self, user_id: UUID, picture_id: UUID) -> None:
        await self.connection.execute(
            "UPDATE profile_pictures SET is_profile_picture = false WHERE user_id = %s AND is_profile_picture",
            (user_id,),
        )
        await self.connection.execute(
            "UPDATE profile_pictures SET is_profile_picture = true WHERE user_id = %s AND id = %s",
            (user_id, picture_id),
        )

    async def delete(self, user_id: UUID, picture_id: UUID) -> None:
        await self.connection.execute(
            "DELETE FROM profile_pictures WHERE user_id = %s AND id = %s", (user_id, picture_id)
        )

    async def both_have_primary_pictures(self, first: UUID, second: UUID) -> bool:
        cursor = await self.connection.execute(
            """
            SELECT 1 FROM profile_pictures
            WHERE user_id IN (%s, %s) AND is_profile_picture
            HAVING count(*) = 2
            """,
            (first, second),
        )
        return await cursor.fetchone() is not None
