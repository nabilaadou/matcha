from math import asin, cos, radians, sin, sqrt
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from redis.asyncio import Redis

from src.exceptions.http import LocationRequired
from src.browse.schemas.candidate import Candidate
from src.browse.repository.browse import BrowseRepository
from src.browse.schemas.browse import BrowseProfile, BrowseQuery, BrowseRequest, BrowseResult
from src.browse.services.ranker import RankerService
from src.browse.services.snapshots import get_snapshot, get_snapshot_redis, save_snapshot
from src.profile.repository.interest import InterestRepository
from src.profile.repository.location import LocationRepository
from src.profile.schemas.location import Location


class BrowseService:
    def __init__(
        self,
        browse_repository: Annotated[BrowseRepository, Depends()],
        location_repository: Annotated[LocationRepository, Depends()],
        interest_repository: Annotated[InterestRepository, Depends()],
        ranker_service: Annotated[RankerService, Depends()],
        redis: Annotated[Redis, Depends(get_snapshot_redis)],
    ) -> None:
        self.browse_repository = browse_repository
        self.location_repository = location_repository
        self.interest_repository = interest_repository
        self.ranker_service = ranker_service
        self.redis = redis

    @staticmethod
    def _distance_km(location: Location, candidate: Candidate) -> float:
        lat1, lon1 = radians(location.latitude), radians(location.longitude)
        lat2, lon2 = radians(candidate.latitude), radians(candidate.longitude)
        haversine = (
            sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
        )
        return 6371.0088 * 2 * asin(sqrt(min(1, haversine)))

    @staticmethod
    def _in_range(value: int, minimum: int | None, maximum: int | None) -> bool:
        return (minimum is None or value >= minimum) and (maximum is None or value <= maximum)

    @staticmethod
    def _filter_profiles(profiles: list[BrowseProfile], query: BrowseQuery) -> list[BrowseProfile]:
        requested_tags = {tag.strip().lower() for tag in query.tags if tag.strip()}
        city = (query.city or "").strip().casefold()
        return [
            profile for profile in profiles
            if (not city or city == (profile.city or "").strip().casefold())
            and BrowseService._in_range(profile.age, query.min_age, query.max_age)
            and BrowseService._in_range(profile.fame_rating, query.min_fame, query.max_fame)
            and BrowseService._in_range(
                len(profile.shared_tags), query.min_shared_tags, query.max_shared_tags
            )
            and (query.max_distance_km is None or profile.distance_km <= query.max_distance_km)
            and (
                not requested_tags
                or (query.tag_match == "all" and requested_tags.issubset(profile.tags))
                or (query.tag_match == "any" and not requested_tags.isdisjoint(profile.tags))
            )
        ]

    @staticmethod
    def _sort_key(profile: BrowseProfile, query: BrowseQuery) -> tuple[float, UUID]:
        value = {
            "age": profile.age,
            "distance": profile.distance_km,
            "fame": profile.fame_rating,
            "shared_tags": len(profile.shared_tags),
            "interest_tags": len(profile.tags),
        }[query.sort]
        return (value if query.order == "asc" else -value, profile.id)

    async def list_profiles(self, viewer_id: UUID, query: BrowseRequest) -> BrowseResult:
        snapshot_id = query.snapshot_id
        if snapshot_id is None:
            profiles = await self._ranked_profiles(viewer_id, query)
            snapshot_id = await save_snapshot(self.redis, viewer_id, query, profiles)
        else:
            profiles = await get_snapshot(self.redis, snapshot_id, viewer_id, query)

        page = profiles[query.offset : query.offset + query.limit]
        if query.snapshot_id is not None and page:
            visible = await self.browse_repository.visible_ids(viewer_id, [profile.id for profile in page])
            page = [profile for profile in page if profile.id in visible]
        items = [
            profile.model_copy(update={"distance_km": float(round(profile.distance_km))})
            for profile in page
        ]
        return BrowseResult(total=len(profiles), items=items, snapshot_id=snapshot_id)

    async def _ranked_profiles(self, viewer_id: UUID, query: BrowseQuery) -> list[BrowseProfile]:
        location = await self.location_repository.get(viewer_id)
        if location is None:
            raise LocationRequired
        interests = set(await self.interest_repository.list_interests(viewer_id))
        candidates = await self.browse_repository.candidates(viewer_id)
        profiles = [
            BrowseProfile(
                id=candidate.id,
                first_name=candidate.first_name,
                last_name=candidate.last_name,
                age=candidate.age,
                city=candidate.city,
                distance_km=self._distance_km(location, candidate),
                fame_rating=candidate.fame_rating,
                shared_tags=sorted(interests.intersection(candidate.tags)),
                tags=candidate.tags,
                picture_id=candidate.picture_id,
            )
            for candidate in candidates
        ]
        if query.sort == "recommended":
            profiles = await self.ranker_service.rank(profiles)
        profiles = self._filter_profiles(profiles, query)
        if query.sort != "recommended":
            profiles.sort(key=lambda profile: self._sort_key(profile, query))

        return profiles
