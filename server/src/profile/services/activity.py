from typing import Annotated
from uuid import UUID

from fastapi import Depends

from src.exceptions.http import ProfileNotFound, ProfilePictureRequired, SameProfile
from src.profile.schemas.activity import (
    AddKind,
    ActivityEntry,
    HistoryKind,
    RemoveKind,
)
from src.profile.repository.activity import ActivityRepository
from src.profile.repository.picture import PictureRepository
from src.profile.repository.profile import ProfileRepository


class ActivityService:
    def __init__(
        self,
        activity_repository: Annotated[ActivityRepository, Depends()],
        profile_repository: Annotated[ProfileRepository, Depends()],
        picture_repository: Annotated[PictureRepository, Depends()],
    ) -> None:
        self.activity_repository = activity_repository
        self.profile_repository = profile_repository
        self.picture_repository = picture_repository

    async def history(
        self, user_id: UUID, kind: HistoryKind, limit: int, offset: int
    ) -> list[ActivityEntry]:
        return await self.activity_repository.history(user_id, kind, limit, offset)

    async def add(self, actor: UUID, target: UUID, kind: AddKind) -> None:
        if actor == target:
            raise SameProfile
        await self.profile_repository.lock_pair(actor, target)
        if await self.profile_repository.get_public(actor, target) is None:
            if kind == "block" and await self.activity_repository.has_block(actor, target):
                return
            raise ProfileNotFound
        if kind == "like" and not await self.picture_repository.both_have_primary_pictures(
            actor, target
        ):
            raise ProfilePictureRequired
        if not await self.activity_repository.record(actor, target, kind):
            return

        if kind == "like":
            await self.profile_repository.change_fame(target, 1)
        elif kind == "block":
            await self._remove_like(actor, target)
            await self._remove_like(target, actor)

    async def remove(self, actor: UUID, target: UUID, kind: RemoveKind) -> None:
        await self.profile_repository.lock_pair(actor, target)
        if kind == "block":
            await self.activity_repository.remove(actor, target, kind)
            return

        await self._remove_like(actor, target)

    async def _remove_like(self, actor: UUID, target: UUID) -> None:
        if await self.activity_repository.remove(actor, target, "like"):
            await self.profile_repository.change_fame(target, -1)
