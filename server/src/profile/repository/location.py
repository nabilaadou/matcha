from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.profile.schemas.location import Location


class LocationRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def get(self, user_id: UUID) -> Location | None:
        async with self.connection.cursor(row_factory=class_row(Location)) as cursor:
            await cursor.execute(
                """
                SELECT source, name, latitude, longitude, accuracy_m, gps_consent_at
                FROM user_locations WHERE user_id = %s AND source IN ('manual', 'browser')
                """,
                (user_id,),
            )
            return await cursor.fetchone()

    async def save(self, user_id: UUID, location: Location) -> Location:
        cursor = await self.connection.execute(
            """
            INSERT INTO user_locations (
                user_id, source, name, latitude, longitude, accuracy_m, gps_consent_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, CASE WHEN %s THEN now() END)
            ON CONFLICT (user_id) DO UPDATE SET
                source = EXCLUDED.source,
                name = EXCLUDED.name,
                latitude = EXCLUDED.latitude,
                longitude = EXCLUDED.longitude,
                accuracy_m = EXCLUDED.accuracy_m,
                gps_consent_at = EXCLUDED.gps_consent_at
            RETURNING gps_consent_at
            """,
            (
                user_id,
                location.source,
                location.name,
                location.latitude,
                location.longitude,
                location.accuracy_m,
                location.source == "browser",
            ),
        )
        location.gps_consent_at = (await cursor.fetchone())[0]
        return location

    async def clear(self, user_id: UUID) -> None:
        await self.connection.execute(
            "DELETE FROM user_locations WHERE user_id = %s",
            (user_id,),
        )
