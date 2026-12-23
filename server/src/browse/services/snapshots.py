from uuid import UUID, uuid4

from fastapi import Request
from pydantic import BaseModel
from redis.asyncio import Redis
from redis.exceptions import RedisError

from src.exceptions.http import BrowseSnapshotExpired, BrowseSnapshotUnavailable
from src.browse.schemas.browse import BrowseProfile, BrowseRequest

TTL_SECONDS = 300
KEY_PREFIX = "matcha:browse:snapshot:"


class BrowseSnapshot(BaseModel):
    viewer_id: UUID
    filters: str
    profiles: list[BrowseProfile]


def get_snapshot_redis(request: Request) -> Redis:
    return request.app.state.redis


def _filters(query: BrowseRequest) -> str:
    return query.model_dump_json(exclude={"snapshot_id", "limit", "offset"})


async def save_snapshot(
    redis: Redis, viewer_id: UUID, query: BrowseRequest, profiles: list[BrowseProfile]
) -> UUID:
    snapshot_id = uuid4()
    snapshot = BrowseSnapshot(viewer_id=viewer_id, filters=_filters(query), profiles=profiles)
    try:
        await redis.set(f"{KEY_PREFIX}{snapshot_id}", snapshot.model_dump_json(), ex=TTL_SECONDS)
    except RedisError:
        raise BrowseSnapshotUnavailable from None
    return snapshot_id


async def get_snapshot(
    redis: Redis, snapshot_id: UUID, viewer_id: UUID, query: BrowseRequest
) -> list[BrowseProfile]:
    try:
        data = await redis.get(f"{KEY_PREFIX}{snapshot_id}")
    except RedisError:
        raise BrowseSnapshotUnavailable from None
    if data is None:
        raise BrowseSnapshotExpired

    snapshot = BrowseSnapshot.model_validate_json(data)
    if snapshot.viewer_id != viewer_id or snapshot.filters != _filters(query):
        raise BrowseSnapshotExpired
    return snapshot.profiles
