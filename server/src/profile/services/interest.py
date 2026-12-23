from typing import Annotated
from uuid import UUID

from fastapi import Depends

from src.profile.repository.interest import InterestRepository


class InterestService:
    def __init__(
        self,
        interest_repository: Annotated[InterestRepository, Depends()],
    ) -> None:
        self.interest_repository = interest_repository

    async def list_interests(self, user_id: UUID) -> list[str]:
        return await self.interest_repository.list_interests(user_id)

    async def search(self, prefix: str) -> list[str]:
        return await self.interest_repository.search(prefix)

    async def add(self, user_id: UUID, tags: list[str]) -> None:
        await self.interest_repository.add(user_id, tags)

    async def remove(self, user_id: UUID, tags: list[str]) -> None:
        await self.interest_repository.remove(user_id, tags)
