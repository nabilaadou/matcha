from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection
from psycopg.rows import class_row

from src.browse.schemas.candidate import Candidate
from src.core.database import get_database_connection


class BrowseRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def candidates(self, viewer_id: UUID) -> list[Candidate]:
        async with self.connection.cursor(row_factory=class_row(Candidate)) as cursor:
            await cursor.execute(
                """
                WITH viewer AS (
                    SELECT id, lower(trim(gender)) AS gender,
                           coalesce(nullif(lower(trim(sexual_preference)), ''), 'bisexual') AS preference
                    FROM users WHERE id = %(viewer)s
                ), candidates AS (
                    SELECT id, first_name, last_name, fame_rating, birth_date,
                           lower(trim(gender)) AS gender,
                           coalesce(nullif(lower(trim(sexual_preference)), ''), 'bisexual') AS preference
                    FROM users
                    WHERE id <> %(viewer)s AND email_verified_at IS NOT NULL
                      AND first_name IS NOT NULL AND last_name IS NOT NULL
                      AND birth_date <= CURRENT_DATE AND nullif(trim(gender), '') IS NOT NULL
                )
                SELECT c.id, c.first_name, c.last_name, c.fame_rating,
                       extract(year FROM age(c.birth_date))::int AS age,
                       l.name AS city, l.latitude, l.longitude, p.id AS picture_id,
                       ARRAY(
                           SELECT tag_name FROM user_interests
                           WHERE user_id = c.id ORDER BY tag_name
                       ) AS tags
                FROM candidates c
                CROSS JOIN viewer v
                JOIN user_locations l ON l.user_id = c.id
                LEFT JOIN profile_pictures p ON p.user_id = c.id AND p.is_profile_picture
                WHERE l.latitude IS NOT NULL AND l.longitude IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                      AND ((b.actor_id = v.id AND b.target_id = c.id)
                        OR (b.actor_id = c.id AND b.target_id = v.id))
                  )
                  AND (v.preference = 'bisexual'
                       OR v.preference IN ('heterosexual', 'straight') AND v.gender <> c.gender
                       OR v.preference IN ('homosexual', 'gay', 'lesbian') AND v.gender = c.gender)
                  AND (c.preference = 'bisexual'
                       OR c.preference IN ('heterosexual', 'straight') AND c.gender <> v.gender
                       OR c.preference IN ('homosexual', 'gay', 'lesbian') AND c.gender = v.gender)
                """,
                {"viewer": viewer_id},
            )
            return await cursor.fetchall()

    async def visible_ids(self, viewer_id: UUID, user_ids: list[UUID]) -> set[UUID]:
        cursor = await self.connection.execute(
            """
            SELECT u.id FROM users u
            WHERE u.id = ANY(%(users)s) AND u.email_verified_at IS NOT NULL
              AND NOT EXISTS (
                  SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                  AND ((b.actor_id = %(viewer)s AND b.target_id = u.id)
                    OR (b.actor_id = u.id AND b.target_id = %(viewer)s))
              )
            """,
            {"viewer": viewer_id, "users": user_ids},
        )
        return {user_id for (user_id,) in await cursor.fetchall()}
