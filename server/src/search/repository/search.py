from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg import AsyncConnection, sql
from psycopg.rows import dict_row

from src.browse.schemas.browse import BrowsePage
from src.core.database import get_database_connection
from src.search.schemas.search import SearchQuery


class SearchRepository:
    def __init__(
        self,
        connection: Annotated[AsyncConnection, Depends(get_database_connection, scope="function")],
    ) -> None:
        self.connection = connection

    async def search(self, viewer_id: UUID, query: SearchQuery) -> BrowsePage:
        sort_column = {
            "age": "age",
            "distance": "distance_km",
            "fame": "fame_rating",
            "shared_tags": "shared_count",
            "interest_tags": "tag_count",
        }[query.sort]
        order_by = sql.SQL("{} {}, id").format(
            sql.Identifier(sort_column), sql.SQL("DESC" if query.order == "desc" else "ASC")
        )
        filters = {
            "min_age": "age >= %(min_age)s",
            "max_age": "age <= %(max_age)s",
            "min_fame": "fame_rating >= %(min_fame)s",
            "max_fame": "fame_rating <= %(max_fame)s",
            "min_shared_tags": "cardinality(shared_tags) >= %(min_shared_tags)s",
            "max_shared_tags": "cardinality(shared_tags) <= %(max_shared_tags)s",
            "max_distance_km": "distance_km <= %(max_distance_km)s",
            "city": "lower(trim(city)) = lower(%(city)s)",
            "tags": (
                "tags && %(tags)s::text[]" if query.tag_match == "any"
                else "tags @> %(tags)s::text[]"
            ),
        }
        params = {"viewer": viewer_id, "limit": query.limit, "offset": query.offset}
        conditions = [sql.SQL("TRUE")]
        for field, predicate in filters.items():
            value = getattr(query, field)
            if value is not None and value != []:
                conditions.append(sql.SQL(predicate))
                params[field] = value

        async with self.connection.cursor(row_factory=dict_row) as cursor:
            await cursor.execute(
                sql.SQL("""
                    WITH profiles AS (
                        SELECT u.id, u.first_name, u.last_name, u.fame_rating,
                               extract(year FROM age(u.birth_date))::int AS age,
                               l.name AS city, p.id AS picture_id,
                               12742.0176 * asin(sqrt(least(1.0,
                                   power(sin(radians(l.latitude - v.latitude) / 2), 2)
                                   + cos(radians(v.latitude)) * cos(radians(l.latitude))
                                   * power(sin(radians(l.longitude - v.longitude) / 2), 2)
                               ))) AS distance_km,
                               tags.all_tags AS tags, tags.shared_tags
                        FROM users u
                        JOIN user_locations l ON l.user_id = u.id
                        JOIN user_locations v ON v.user_id = %(viewer)s
                        LEFT JOIN profile_pictures p ON p.user_id = u.id AND p.is_profile_picture
                        CROSS JOIN LATERAL (
                            SELECT ARRAY(
                                SELECT tag_name FROM user_interests WHERE user_id = u.id
                                ORDER BY tag_name
                            ) AS all_tags, ARRAY(
                                SELECT c.tag_name FROM user_interests c
                                JOIN user_interests t ON t.tag_name = c.tag_name
                                WHERE c.user_id = u.id AND t.user_id = %(viewer)s
                                ORDER BY c.tag_name
                            ) AS shared_tags
                        ) tags
                        WHERE u.id <> %(viewer)s AND u.email_verified_at IS NOT NULL
                          AND u.first_name IS NOT NULL AND u.last_name IS NOT NULL
                          AND u.birth_date <= CURRENT_DATE
                          AND l.latitude IS NOT NULL AND l.longitude IS NOT NULL
                          AND v.latitude IS NOT NULL AND v.longitude IS NOT NULL
                          AND v.source IN ('manual', 'browser')
                          AND NOT EXISTS (
                              SELECT 1 FROM profile_activity b WHERE b.kind = 'block'
                              AND ((b.actor_id = %(viewer)s AND b.target_id = u.id)
                                OR (b.actor_id = u.id AND b.target_id = %(viewer)s))
                          )
                    ), filtered AS (
                        SELECT *, cardinality(tags) AS tag_count,
                                  cardinality(shared_tags) AS shared_count
                        FROM profiles
                        WHERE {filters}
                    ), page AS (
                        SELECT * FROM filtered
                        ORDER BY {order_by}
                        LIMIT %(limit)s OFFSET %(offset)s
                    )
                    SELECT totals.total, page.*
                    FROM (SELECT count(*) AS total FROM filtered) totals
                    LEFT JOIN page ON TRUE
                    ORDER BY {order_by}
                """).format(order_by=order_by, filters=sql.SQL(" AND ").join(conditions)),
                params,
            )
            rows = await cursor.fetchall()
        return BrowsePage(total=rows[0]["total"], items=[row for row in rows if row["id"] is not None])
