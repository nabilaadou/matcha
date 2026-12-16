from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.user.schemas.location import Location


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
                SELECT location_source AS source, location_name AS name,
                       latitude, longitude, location_accuracy_m AS accuracy_m, gps_consent_at
                FROM users WHERE id = %s AND location_source IN ('manual', 'browser')
                """,
                (user_id,),
            )
            return await cursor.fetchone()

    async def save(self, user_id: UUID, location: Location) -> Location:
        cursor = await self.connection.execute(
            """
            UPDATE users SET location_source = %s, location_name = %s,
                latitude = %s, longitude = %s, location_accuracy_m = %s,
                gps_consent_at = CASE WHEN %s THEN now() ELSE NULL END
            WHERE id = %s RETURNING gps_consent_at
            """,
            (
                location.source,
                location.name,
                location.latitude,
                location.longitude,
                location.accuracy_m,
                location.source == "browser",
                user_id,
            ),
        )
        location.gps_consent_at = (await cursor.fetchone())[0]
        return location

    async def clear(self, user_id: UUID) -> None:
        await self.connection.execute(
            """
            UPDATE users SET location_source = NULL, location_name = NULL,
                latitude = NULL, longitude = NULL, location_accuracy_m = NULL, gps_consent_at = NULL
            WHERE id = %s
            """,
            (user_id,),
        )
