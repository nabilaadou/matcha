from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.user.schemas.picture import Picture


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
