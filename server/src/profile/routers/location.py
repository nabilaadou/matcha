from typing import Annotated

from fastapi import APIRouter, Depends

from src.auth.dependencies import get_current_session
from src.auth.schemas.session import Principal
from src.profile.schemas.location import Location, LocationUpdate
from src.profile.services.location import LocationService

router = APIRouter(prefix="/users/me/location", tags=["users"])


@router.get("")
async def get_location(
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
) -> Location | None:
    return await location_service.get(current.user_id)


@router.put("")
async def save_location(
    update: LocationUpdate,
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
) -> Location:
    return await location_service.save(current.user_id, update)


@router.delete("", status_code=204)
async def clear_location(
    current: Annotated[Principal, Depends(get_current_session)],
    location_service: Annotated[LocationService, Depends()],
) -> None:
    await location_service.clear(current.user_id)
