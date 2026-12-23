from typing import Annotated
from uuid import UUID

from fastapi import Depends

from src.exceptions.http import ProfileNotFound
from src.profile.repository.activity import ActivityRepository
from src.profile.repository.profile import ProfileRepository
from src.profile.schemas.profile import PublicProfile


class PublicProfileService:
    def __init__(
        self,
        profile_repository: Annotated[ProfileRepository, Depends()],
        activity_repository: Annotated[ActivityRepository, Depends()],
    ) -> None:
        self.profile_repository = profile_repository
        self.activity_repository = activity_repository

    async def get(self, viewer: UUID, target: UUID) -> PublicProfile:
        profile = await self.profile_repository.get_public(viewer, target)
        if profile is None:
            raise ProfileNotFound
        return profile

    async def view(self, viewer: UUID, target: UUID) -> PublicProfile:
        if viewer == target:
            return await self.get(viewer, target)

        await self.profile_repository.lock_pair(viewer, target)
        profile = await self.get(viewer, target)
        await self.activity_repository.touch_view(viewer, target)
        return profile
