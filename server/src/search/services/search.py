from typing import Annotated
from uuid import UUID

from fastapi import Depends

from src.browse.schemas.browse import BrowsePage
from src.search.repository.search import SearchRepository
from src.search.schemas.search import SearchQuery


class SearchService:
    def __init__(self, repository: Annotated[SearchRepository, Depends()]) -> None:
        self.repository = repository

    async def search(self, viewer_id: UUID, query: SearchQuery) -> BrowsePage:
        filters = query.model_copy(update={
            "city": (query.city or "").strip() or None,
            "tags": sorted({tag.strip().lower() for tag in query.tags if tag.strip()}),
        })
        page = await self.repository.search(viewer_id, filters)
        for profile in page.items:
            profile.distance_km = float(round(profile.distance_km))
        return page
