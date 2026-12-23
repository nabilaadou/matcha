from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection, sql
from psycopg.rows import class_row

from src.core.database import get_database_connection
from src.profile.schemas.profile import Profile, PublicProfile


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
                       biography, birth_date, fame_rating,
                       EXISTS (SELECT 1 FROM profile_pictures
                               WHERE user_id = u.id AND is_profile_picture) AS has_primary_picture,
                       EXISTS (SELECT 1 FROM user_interests
                               WHERE user_id = u.id) AS has_interests,
                       EXISTS (SELECT 1 FROM user_locations
                               WHERE user_id = u.id AND name IS NOT NULL
                                 AND latitude IS NOT NULL AND longitude IS NOT NULL) AS has_location
                FROM users u WHERE u.id = %s
                """,
                (user_id,),
            )
            return await cursor.fetchone()

    async def lock(self, user_id: UUID) -> bool:
        cursor = await self.connection.execute(
            "SELECT id FROM users WHERE id = %s FOR UPDATE", (user_id,)
        )
        return await cursor.fetchone() is not None

    async def update(self, user_id: UUID, fields: dict[str, str | date | None]) -> None:
        if not fields:
            return
        assignments = []
        parameters: list[str | date | UUID | None] = []
        for column_name, value in fields.items():
            column = sql.Identifier(column_name)
            assignments.append(sql.SQL("{} = %s").format(column))
            parameters.append(value)

        set_clause = sql.SQL(", ").join(assignments)
        query = sql.SQL("UPDATE users SET {} WHERE id = %s").format(set_clause)
        parameters.append(user_id)
        await self.connection.execute(query, parameters)

    async def get_public(self, viewer: UUID, target: UUID) -> PublicProfile | None:
        async with self.connection.cursor(row_factory=class_row(PublicProfile)) as cursor:
            await cursor.execute(
                """
                SELECT u.id, u.username, u.first_name, u.last_name,
                       extract(year FROM age(u.birth_date))::int AS age,
                       u.gender, u.sexual_preference, u.biography, l.name AS city, u.fame_rating,
                       greatest(u.last_seen_at, (
                           SELECT max(last_seen_at) FROM sessions WHERE user_id = u.id
                       )) AS last_seen_at,
                       ARRAY(SELECT tag_name FROM user_interests WHERE user_id = u.id
                             ORDER BY tag_name) AS tags,
                       ARRAY(SELECT id FROM profile_pictures WHERE user_id = u.id
                             ORDER BY is_profile_picture DESC, created_at, id) AS picture_ids,
                       EXISTS(SELECT 1 FROM profile_activity WHERE kind = 'like'
                              AND actor_id = %(viewer)s AND target_id = u.id) AS liked,
                       EXISTS(SELECT 1 FROM profile_activity WHERE kind = 'like'
                              AND actor_id = u.id AND target_id = %(viewer)s) AS liked_by
                FROM users u LEFT JOIN user_locations l ON l.user_id = u.id
                WHERE u.id = %(target)s AND u.email_verified_at IS NOT NULL
                  AND NOT EXISTS (
                      SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                      AND ((b.actor_id = %(viewer)s AND b.target_id = u.id)
                        OR (b.actor_id = u.id AND b.target_id = %(viewer)s))
                  )
                """,
                {"viewer": viewer, "target": target},
            )
            return await cursor.fetchone()

    async def lock_pair(self, first: UUID, second: UUID) -> None:
        await self.connection.execute(
            "SELECT id FROM users WHERE id IN (%s, %s) ORDER BY id FOR UPDATE",
            (first, second),
        )

    async def change_fame(self, user_id: UUID, delta: int) -> None:
        await self.connection.execute(
            "UPDATE users SET fame_rating = greatest(0, fame_rating + %s) WHERE id = %s",
            (delta, user_id),
        )
