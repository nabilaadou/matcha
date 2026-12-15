from typing import Annotated
from uuid import UUID

from fastapi import Depends
from psycopg.errors import ForeignKeyViolation

from src.exceptions.business import UnknownInterest
from src.user.repository.interest import InterestRepository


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
        try:
            await self.interest_repository.add(user_id, tags)
        except ForeignKeyViolation:
            raise UnknownInterest from None

    async def remove(self, user_id: UUID, tags: list[str]) -> None:
        await self.interest_repository.remove(user_id, tags)
