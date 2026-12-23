from typing import Annotated
from uuid import UUID

from fastapi import Depends

from src.profile.repository.location import LocationRepository
from src.profile.schemas.location import Location, LocationUpdate
from src.profile.services.geocoder import GeocoderService


class LocationService:
    def __init__(
        self,
        location_repository: Annotated[LocationRepository, Depends()],
        geocoder_service: Annotated[GeocoderService, Depends()],
    ) -> None:
        self.geocoder_service = geocoder_service
        self.location_repository = location_repository

    async def get(self, user_id: UUID) -> Location | None:
        return await self.location_repository.get(user_id)

    async def save(self, user_id: UUID, update: LocationUpdate) -> Location:
        name = await self.geocoder_service.get_city(update.latitude, update.longitude)
        location = Location(**update.model_dump(), name=name)
        return await self.location_repository.save(user_id, location)

    async def clear(self, user_id: UUID) -> None:
        await self.location_repository.clear(user_id)
